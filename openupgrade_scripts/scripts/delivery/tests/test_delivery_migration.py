from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestDeliveryMigration(TransactionCase):
    def test_cash_on_delivery_method_provider(self):
        """the cash on delivery method belongs to the cash on delivery provider"""
        self.assertEqual(
            self.env.ref("delivery.payment_method_cash_on_delivery").provider_id,
            self.env.ref("delivery.payment_provider_cod"),
        )
