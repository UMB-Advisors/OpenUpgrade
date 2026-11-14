from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestStockAccountMigration(TransactionCase):
    def _move(self, ref):
        return self.env["account.move"].search([("ref", "=", ref)])

    def test_stock_valuation_closing(self):
        """v19 closing ids in ir.config_parameter become v20 inventory closings"""
        past = self._move("OpenUpgrade v20 closing past")
        today = self._move("OpenUpgrade v20 closing today")
        draft = self._move("OpenUpgrade v20 closing draft")
        company = past.company_id
        self.assertTrue(all((past + today + draft).mapped("inventory_closing")))
        # posted on another day: end of the move's day, as v19 computed it
        self.assertEqual(
            past.closing_datetime, company._to_datetime_upper_bound(past.date)
        )
        # posted on the move's day: the moment it was posted
        self.assertTrue(today.closing_datetime)
        self.assertNotEqual(
            today.closing_datetime, company._to_datetime_upper_bound(today.date)
        )
        self.assertEqual(company._get_last_closing_date(), today.closing_datetime)
        self.assertFalse(
            self.env["ir.config_parameter"]
            .sudo()
            .search([("key", "=like", "%.stock_valuation_closing_ids")])
        )

    def test_stock_valuation_cron_action(self):
        """the cron's server action moves to account with the cron"""
        cron = self.env.ref("account.ir_cron_post_stock_valuation")
        self.assertEqual(
            self.env.ref("account.ir_cron_post_stock_valuation_ir_actions_server"),
            cron.ir_actions_server_id,
        )
        self.assertFalse(
            self.env.ref(
                "stock_account.ir_cron_post_stock_valuation_ir_actions_server",
                raise_if_not_found=False,
            )
        )
