from odoo.tests import TransactionCase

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
        """the new pay on invoice provider is configured as on a fresh database"""
        provider = self.env.ref("payment.payment_provider_pay_on_invoice")
        self.assertEqual(provider.code, "custom")
        self.assertEqual(provider.custom_mode, "pay_on_invoice")
        method = self.env.ref("payment_custom.payment_method_pay_on_invoice")
        self.assertEqual(method.provider_id, provider)
        self.assertTrue(method.active)
        companies = self.env["res.company"].search([("parent_id", "=", False)])
        providers = self.env["payment.provider"].search(
            [("code", "=", "custom"), ("custom_mode", "=", "pay_on_invoice")]
        )
        self.assertEqual(providers.company_id, companies)
