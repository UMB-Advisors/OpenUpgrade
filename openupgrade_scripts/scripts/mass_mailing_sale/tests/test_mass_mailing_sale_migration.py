from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestMassMailingSaleMigration(TransactionCase):
    def test_mailing_counters(self):
        """a v19 mailing still counts its quotation and invoiced amount"""
        mailing = self.env["mailing.mailing"].search(
            [("subject", "=", "OU v19 sale mailing")]
        )
        invoice = self.env["account.move"].search(
            [("ref", "=", "OU v19 mailing invoice")]
        )
        self.assertEqual(mailing.sale_quotation_count, 1)
        self.assertEqual(invoice.utm_reference, mailing)
        self.assertAlmostEqual(
            mailing.sale_invoiced_amount, invoice.amount_total_signed, places=2
        )

    def test_data_source_not_attributed(self):
        """orders of a data source a mailing used are not tied to that mailing"""
        source = self.env.ref("sale.utm_source_sale_order_0", raise_if_not_found=False)
        if not source:
            self.skipTest("no sale demo data")
        orders = self.env["sale.order"].search([("source_id", "=", source.id)])
        self.assertTrue(orders)
        self.assertFalse(orders.filtered("utm_reference"))

    def test_exported_source_attributed(self):
        """an __export__ xmlid on a mailing's own source doesn't stop attribution"""
        mailing = self.env["mailing.mailing"].search(
            [("subject", "=", "OU v19 exported sale mailing")]
        )
        order = self.env["sale.order"].search(
            [("client_order_ref", "=", "OU v19 exported mailing order")]
        )
        self.assertTrue(
            self.env["ir.model.data"].search_count(
                [
                    ("module", "=", "__export__"),
                    ("model", "=", "utm.source"),
                    ("res_id", "=", mailing.source_id.id),
                ]
            )
        )
        self.assertEqual(order.utm_reference, mailing)
