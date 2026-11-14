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
