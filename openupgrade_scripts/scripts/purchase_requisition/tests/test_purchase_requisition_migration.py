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
