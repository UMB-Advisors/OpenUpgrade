from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPosSelfOrderMigration(TransactionCase):
    def test_category_configs(self):
        """pos.category pos_config_ids moved to point_of_sale, the links stay"""
        self.env.cr.execute(
            "SELECT pos_category_id, pos_config_id FROM ou_g3_pos_self_order"
        )
        before = sorted(self.env.cr.fetchall())
        self.assertTrue(before)
        categories = self.env["pos.category"].with_context(active_test=False).search([])
        after = sorted(
            (category.id, config.id)
            for category in categories
            for config in category.pos_config_ids
        )
        self.assertEqual(after, before)
        field = self.env["ir.model.fields"]._get("pos.category", "pos_config_ids")
        self.assertIn("point_of_sale", field.modules.split(", "))

    def test_mail_templates(self):
        """the noupdate templates got the 20.0 body"""
        for xmlid in ("delivery_email_template", "takeout_email_template"):
            template = self.env.ref(f"pos_self_order.{xmlid}")
            self.assertIn("pos-self-order/receipt", template.body_html)
