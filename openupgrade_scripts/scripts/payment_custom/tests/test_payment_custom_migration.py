from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestPaymentCustomMigration(TransactionCase):
    def test_redirect_form_view(self):
        """
        Custom providers use the generic redirect form, so _process_end can delete
        the v19 payment_custom.redirect_form (these tests run before it does)
        """
        self.assertEqual(
            self.env.ref("payment.payment_provider_transfer").redirect_form_view_id,
            self.env.ref("payment.generic_redirect_form"),
        )

    def test_pay_on_invoice(self):
        """the new pay on invoice provider is data only: archived, method inactive"""
        provider = self.env.ref("payment.payment_provider_pay_on_invoice")
        self.assertEqual(provider.code, "custom")
        self.assertEqual(provider.custom_mode, "pay_on_invoice")
        self.assertFalse(provider.active)
        method = self.env.ref("payment_custom.payment_method_pay_on_invoice")
        self.assertEqual(method.provider_id, provider)
        self.assertFalse(method.active)
        providers = (
            self.env["payment.provider"]
            .with_context(active_test=False)
            .search([("code", "=", "custom"), ("custom_mode", "=", "pay_on_invoice")])
        )
        self.assertEqual(providers, provider)


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPaymentCustomNewRows(TransactionCase):
    def test_no_new_rows_without_xmlid(self):
        """
        Providers, payment methods and their attachments the upgrade creates come
        from module data: a new provider has an xmlid, a new method has one or
        belongs to a provider that has one or existed on 19.0 (split copies), and
        a new attachment belongs to such a record
        """
        # 20.0 has no ir.config_parameter.get_param
        params = dict(
            self.env["ir.config_parameter"]
            .sudo()
            .search([("key", "=like", "openupgrade_payment_test.max_id.%")])
            .mapped(lambda p: (p.key.rsplit(".", 1)[1], p.value))
        )
        max_id = {
            table: params.get(table)
            for table in ("payment_provider", "payment_method", "ir_attachment")
        }
        if not all(max_id.values()):
            self.skipTest("the payment 19.0 data snippet did not run")
        self.env.cr.execute(
            """
            WITH xmlid AS (
                SELECT model, res_id FROM ir_model_data
                WHERE model IN ('payment.provider', 'payment.method')
            ), stray_provider AS (
                SELECT p.id FROM payment_provider p
                WHERE p.id > %(provider)s
                    AND (p.id, 'payment.provider') NOT IN (
                        SELECT res_id, model FROM xmlid)
            ), stray_method AS (
                SELECT m.id FROM payment_method m
                WHERE m.id > %(method)s
                    AND (m.id, 'payment.method') NOT IN (
                        SELECT res_id, model FROM xmlid)
                    AND (m.provider_id > %(provider)s OR m.provider_id IS NULL)
                    AND (m.provider_id, 'payment.provider') NOT IN (
                        SELECT res_id, model FROM xmlid)
            )
            SELECT 'payment.provider', id FROM stray_provider
            UNION ALL SELECT 'payment.method', id FROM stray_method
            UNION ALL
            SELECT 'ir.attachment', a.id FROM ir_attachment a
            WHERE a.id > %(attachment)s
                AND (
                    (a.res_model = 'payment.provider'
                        AND (a.res_id IN (SELECT id FROM stray_provider)
                            OR a.res_id NOT IN (SELECT id FROM payment_provider)))
                    OR (a.res_model = 'payment.method'
                        AND (a.res_id IN (SELECT id FROM stray_method)
                            OR a.res_id NOT IN (SELECT id FROM payment_method)))
                )
            ORDER BY 1, 2
            """,
            {
                "provider": int(max_id["payment_provider"]),
                "method": int(max_id["payment_method"]),
                "attachment": int(max_id["ir_attachment"]),
            },
        )
        self.assertEqual(self.env.cr.fetchall(), [])
