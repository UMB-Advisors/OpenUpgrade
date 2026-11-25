from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestIapMigration(TransactionCase):
    def test_balance_amount(self):
        """balance_amount is filled from the v19 balance text"""
        account = self.env["iap.account"].search([("name", "=", "OU v19 account")])
        self.assertEqual(account.balance_amount, 123.4567)
        self.assertEqual(account.balance, "123.4567 Credits")
