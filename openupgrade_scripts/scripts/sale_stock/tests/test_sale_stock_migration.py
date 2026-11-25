from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestSaleStockMigration(TransactionCase):
    def test_security_lead(self):
        """fractional v19 security lead days are rounded up, not down"""
        company = self.env["res.company"].search([("security_lead", "!=", 0)])
        self.assertEqual(company.mapped("security_lead"), [1])
