from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestStockSmsMigration(TransactionCase):
    def test_delivery_sms_body(self):
        """an unedited v19 delivery SMS template gets the v20 in-store wording"""
        template = self.env.ref("stock_sms.sms_template_data_stock_delivery")
        self.assertIn("has been collected", template.with_context(lang="en_US").body)
