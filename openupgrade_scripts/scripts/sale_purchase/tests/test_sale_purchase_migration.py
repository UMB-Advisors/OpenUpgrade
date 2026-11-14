from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestSalePurchaseMigration(TransactionCase):
    def _template(self, name):
        return self.env["product.template"].search([("name", "=", name)])

    def test_service_tracking_subcontract(self):
        """v19 'Subcontract Service' becomes service_tracking 'subcontract'"""
        subcontracted = self._template("OpenUpgrade v20 subcontracted")
        self.assertEqual(subcontracted.service_tracking, "subcontract")
        self.assertTrue(subcontracted.purchase_ok)
        # one service_tracking per product in v20: the project setting is kept
        self.assertEqual(
            self._template("OpenUpgrade v20 subcontracted project").service_tracking,
            "project_only",
        )
        self.assertEqual(
            self._template("OpenUpgrade v20 not subcontracted").service_tracking, "no"
        )

    def test_service_tracking_subcontract_ir_default(self):
        """a v19 service subcontracted through the company's ir.default fallback"""
        by_default = self._template("OpenUpgrade v20 subcontracted by default")
        self.assertEqual(by_default.service_tracking, "subcontract")
        self.assertTrue(by_default.purchase_ok)
