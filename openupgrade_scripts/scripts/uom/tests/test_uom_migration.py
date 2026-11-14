from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestUomMigration(TransactionCase):
    def test_ton_name(self):
        """The ton, still on its v19 default name, gets the v20 name"""
        self.assertEqual(
            self.env.ref("uom.product_uom_ton").with_context(lang="en_US").name, "t"
        )

    def test_renamed_action_and_views(self):
        """Saved filters and inheriting views follow the renamed action and views"""
        uom_filter = self.env["ir.filters"].search([("name", "=", "OU v19 uom filter")])
        self.assertEqual(
            uom_filter.action_id.id, self.env.ref("uom.uom_uom_action_list").id
        )
        view = self.env["ir.ui.view"].search(
            [("name", "=", "OU v19 uom form customisation")]
        )
        self.assertEqual(view.inherit_id, self.env.ref("uom.uom_uom_view_form"))
        for old in ("form_action", "form_view", "tree_view"):
            self.assertFalse(
                self.env.ref(f"uom.product_uom_{old}", raise_if_not_found=False)
            )
