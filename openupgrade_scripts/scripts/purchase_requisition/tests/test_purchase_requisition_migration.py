import importlib.util
import os

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPurchaseRequisitionMigration(TransactionCase):
    def test_line_uom(self):
        """the unit of a requisition line is uom_id now, not the product's"""
        requisition = self.env["purchase.requisition"].search(
            [("reference", "=", "OU requisition")]
        )
        self.assertEqual(
            requisition.line_ids.uom_id, self.env.ref("uom.product_uom_dozen")
        )

    def test_purchase_alternative(self):
        """v19 alternatives exist (demo), so purchase_alternative is installed
        and the alternative RFQs are still linked"""
        module = self.env["ir.module.module"].search(
            [("name", "=", "purchase_alternative")]
        )
        self.assertEqual(module.state, "installed")
        self.assertEqual(
            self.env["ir.model"]._get("purchase.order.group").modules,
            "purchase_alternative",
        )
        groups = self.env["purchase.order.group"].search([])
        self.assertTrue(groups)
        for group in groups:
            self.assertGreater(len(group.order_ids), 1)
            for order in group.order_ids:
                self.assertEqual(order.purchase_group_id, group)
                self.assertTrue(order.alternative_po_ids)
        self.assertFalse(
            self.env.ref(
                "purchase_requisition.group_purchase_alternatives",
                raise_if_not_found=False,
            )
        )

    def test_purchase_alternative_direct_member(self):
        """a user in the v19 group directly, with the setting off and no
        alternative RFQ, also gets purchase_alternative installed. The demo
        database has alternatives, so the pre-migration check runs here on an
        empty purchase_order_group (a temporary table that hides the real one)"""
        path = os.path.join(
            os.path.dirname(__file__), os.pardir, "20.0.0.1", "pre-migration.py"
        )
        spec = importlib.util.spec_from_file_location("ou_pr_pre", path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        group = self.env["res.groups"].create({"name": "OU v19 alternatives"})
        self.env["ir.model.data"].create(
            {
                "module": "purchase_requisition",
                "name": "group_purchase_alternatives",
                "model": "res.groups",
                "res_id": group.id,
            }
        )
        self.env.ref("base.user_demo").group_ids = [(4, group.id)]
        self.env.flush_all()
        self.env.cr.execute("CREATE TEMP TABLE purchase_order_group (id int)")
        self.env.cr.execute(
            "UPDATE ir_module_module SET state = 'uninstalled'"
            " WHERE name = 'purchase_alternative'"
        )
        script._purchase_alternative(self.env)
        self.env.cr.execute(
            "SELECT state FROM ir_module_module WHERE name = 'purchase_alternative'"
        )
        self.assertEqual(self.env.cr.fetchone()[0], "to install")
