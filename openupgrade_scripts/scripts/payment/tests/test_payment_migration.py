import logging

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test

_logger = logging.getLogger(__name__)


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPaymentMigration(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kept = {
            key[len("openupgrade_payment_test.") :]: value
            for key, value in cls.env["ir.config_parameter"]
            .sudo()
            .search([("key", "=like", "openupgrade_payment_test.%")])
            .mapped(lambda p: (p.key, p.value))
        }
        cls.demo = cls.env.ref("payment.payment_provider_demo")
        cls.stripe = cls.env.ref("payment.payment_provider_stripe")
        cls.transfer = cls.env.ref("payment.payment_provider_transfer")
        cls.Method = cls.env["payment.method"].with_context(active_test=False)
        if not cls.kept:
            _logger.warning(
                "payment migration tests skipped: the 19.0 data snippet did not run "
                "(it needs payment_demo and payment_stripe installed)"
            )

    def setUp(self):
        super().setUp()
        if not self.kept:
            self.skipTest("the 19.0 data snippet needs payment_demo and payment_stripe")

    def _method(self, provider, code):
        return self.Method.search(
            [("provider_id", "=", provider.id), ("code", "=", code)]
        )

    def test_provider_state(self):
        """v19 state becomes is_live/active"""
        self.assertEqual((self.transfer.is_live, self.transfer.active), (True, True))
        self.assertEqual((self.demo.is_live, self.demo.active), (False, True))
        stripe = self.stripe.with_context(active_test=False)
        self.assertEqual((stripe.is_live, stripe.active), (False, False))
        # placeholder of an uninstalled module stays active, as on a fresh database
        adyen = self.env.ref("payment.payment_provider_adyen")
        self.assertEqual((adyen.is_live, adyen.active), (False, True))

    def test_provider_id_constraints(self):
        """provider_id is NOT NULL, and each provider has a code at most once"""
        self.env.cr.execute(
            """
            SELECT attnotnull FROM pg_attribute
            WHERE attrelid = 'payment_method'::regclass AND attname = 'provider_id'
            """
        )
        self.assertTrue(self.env.cr.fetchone()[0])
        self.env.cr.execute(
            """
            SELECT provider_id, code FROM payment_method
            GROUP BY 1, 2 HAVING count(*) > 1
            """
        )
        self.assertFalse(self.env.cr.fetchall())

    def test_shared_method_split(self):
        """card, shared by stripe and demo in v19, is one row per provider"""
        stripe_card = self._method(self.stripe, "card")
        demo_card = self._method(self.demo, "card")
        self.assertEqual(len(stripe_card), 1)
        self.assertEqual(len(demo_card), 1)
        self.assertEqual(
            stripe_card, self.env.ref("payment_stripe.payment_method_card")
        )
        # the keeper is the row the v20 data names; demo gets the copy
        self.assertEqual(stripe_card.id, int(self.kept["card"]))
        self.assertNotEqual(demo_card, stripe_card)
        self.assertTrue(demo_card.image)
        self.assertFalse(demo_card.get_external_id()[demo_card.id])
        # brands follow their primary method per provider
        for provider, primary in ((self.stripe, stripe_card), (self.demo, demo_card)):
            visa = self._method(provider, "visa")
            self.assertEqual(len(visa), 1)
            self.assertEqual(visa.primary_payment_method_id, primary)
            # active in v19; on demo the token's pair came first
            self.assertTrue(visa.active)
        self.assertFalse(
            self.env.ref("payment.payment_method_card", raise_if_not_found=False)
        )
        # the hand-made duplicate is merged into card and hands over its xmlid and
        # brands; hand-made brands are kept
        self.assertFalse(self.Method.browse(int(self.kept["card_copy"])).exists())
        self.assertEqual(self.env.ref("__export__.openupgrade_card_copy"), stripe_card)
        for provider, primary in ((self.stripe, stripe_card), (self.demo, demo_card)):
            for code in ("ou_brand", "ou_copy_brand"):
                brand = self._method(provider, code)
                self.assertEqual(brand.primary_payment_method_id, primary)
                self.assertFalse(brand.active)

    def test_merged_duplicates(self):
        """the kept row of a merge is active if the merged one was; a method merged
        into different rows per provider has its brand follow each of them"""
        ideal = self._method(self.stripe, "ideal")
        self.assertEqual(ideal.id, int(self.kept["ideal"]))
        self.assertTrue(ideal.active)
        dup_a, dup_b, dup_c = self.Method.browse(
            [int(i) for i in self.kept["dups"].split(",")]
        )
        self.assertFalse(dup_c.exists())
        self.assertEqual(self._method(self.demo, "ou_dup"), dup_a)
        self.assertEqual(self._method(self.stripe, "ou_dup"), dup_b)
        for provider, primary in ((self.demo, dup_a), (self.stripe, dup_b)):
            brand = self._method(provider, "ou_dup_brand")
            self.assertEqual(len(brand), 1)
            self.assertEqual(brand.primary_payment_method_id, primary)
        # one xmlid: the row on the lower provider
        lower = dup_a if self.demo.id < self.stripe.id else dup_b
        self.assertEqual(self.env.ref("__export__.openupgrade_dup_c"), lower)

    def test_outside_references(self):
        """references from other tables survive: an unoffered method is kept
        archived, and merged duplicates collapse to one relation row"""
        self.env.cr.execute("SELECT method_id FROM openupgrade_payment_test_ref")
        orphan = self.Method.browse(self.env.cr.fetchone()[0])
        self.assertEqual(orphan.id, int(self.kept["orphan"]))
        self.assertEqual(orphan.code, "ou_orphan")
        self.assertTrue(orphan.provider_id)
        self.assertFalse(orphan.active)
        self.env.cr.execute(
            """
            SELECT record_id, method_id FROM openupgrade_payment_test_rel
            ORDER BY 1, 2
            """
        )
        rows = self.env.cr.fetchall()
        card = self._method(self.stripe, "card")
        ideal = self._method(self.stripe, "ideal")
        self.assertEqual(rows, [(1, card.id), (2, card.id), (3, ideal.id)])

    def test_company_copy(self):
        """the second company's wire transfer provider keeps its own method"""
        transfer2 = self.env["payment.provider"].browse(int(self.kept["transfer2"]))
        main = self._method(self.transfer, "wire_transfer")
        copy = self._method(transfer2, "wire_transfer")
        self.assertEqual(
            main, self.env.ref("payment_custom.payment_method_wire_transfer")
        )
        self.assertEqual(len(copy), 1)
        self.assertNotEqual(copy, main)
        # payment_custom: the generated v19 message is replaced, a custom one kept
        self.assertEqual(
            self.transfer.pending_msg, "<p>Please find the payment details below.</p>"
        )
        self.assertEqual(transfer2.pending_msg, "<p>Our own instructions</p>")

    def test_tokens_and_transactions(self):
        """tokens and transactions use their own provider's row and keep invoices"""
        tokens = (
            self.env["payment.token"]
            .with_context(active_test=False)
            .browse([int(i) for i in self.kept["tokens"].split(",")])
        )
        self.assertEqual(
            tokens.mapped(lambda t: (t.provider_id, t.payment_method_id.provider_id)),
            [(t.provider_id, t.provider_id) for t in tokens],
        )
        self.assertEqual(tokens[0].payment_method_id.code, "visa")
        txs = self.env["payment.transaction"].search(
            [("reference", "=like", "OU-PAY-%")], order="reference"
        )
        self.assertEqual(
            txs.mapped("reference"),
            [
                "OU-PAY-ADYEN-CARD",
                "OU-PAY-DEMO-CARD",
                "OU-PAY-DEMO-PAYPAL",
                "OU-PAY-STRIPE-CARD",
            ],
        )
        for tx in txs:
            self.assertEqual(tx.payment_method_id.provider_id, tx.provider_id)
            self.assertEqual(len(tx.invoice_ids), 1)
            self.assertEqual(tx.state, "done")
        adyen_card, demo_card, demo_paypal, stripe_card = txs
        # rows only kept for history are archived; the uninstalled module's one
        # carries its v20 xmlid, so installing payment_adyen later reuses it
        self.assertTrue(demo_card.payment_method_id.active)
        self.assertTrue(stripe_card.payment_method_id.active)
        self.assertFalse(demo_paypal.payment_method_id.active)
        self.assertFalse(adyen_card.payment_method_id.active)
        self.assertEqual(
            adyen_card.payment_method_id.get_external_id()[
                adyen_card.payment_method_id.id
            ],
            "payment_adyen.payment_method_card",
        )
        self.assertEqual(adyen_card.amount, adyen_card.invoice_ids.amount_total)
        self.assertEqual(tokens[2].payment_method_id, stripe_card.payment_method_id)
        self.assertEqual(demo_card.amount, demo_card.invoice_ids.amount_total)
        self.assertEqual(stripe_card.amount, stripe_card.invoice_ids.amount_total)
        self.assertEqual(demo_paypal.invoice_ids, stripe_card.invoice_ids)
        self.assertEqual(demo_paypal.payment_method_id.code, "paypal")
        self.assertEqual(stripe_card.token_id, tokens[1])

    def test_obsolete_methods(self):
        """methods only linked to uninstalled provider modules are gone"""
        self.assertFalse(self.Method.search([("code", "=", "bancnet")]))
        self.assertFalse(
            self.env["ir.model.data"].search(
                [("model", "=", "payment.method"), ("module", "=", "payment")]
            )
        )

    def test_cron(self):
        """the v19 post-processing cron is reused"""
        self.assertEqual(
            self.env.ref("payment.post_processing_cron").id, int(self.kept["cron"])
        )
