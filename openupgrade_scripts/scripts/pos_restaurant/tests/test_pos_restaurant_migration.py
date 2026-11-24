from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPosRestaurantMigration(TransactionCase):
    def test_table_layout(self):
        """position, size, shape and color of every table are in floor_plan_layout"""
        self.env.cr.execute(
            "SELECT id, shape, color, position_h, position_v, width, height "
            "FROM ou_g3_restaurant_table"
        )
        rows = self.env.cr.fetchall()
        self.assertTrue(rows)
        tables = self.env["restaurant.table"].with_context(active_test=False)
        for table_id, shape, color, left, top, width, height in rows:
            if shape == "round":
                shape = "circle" if width == height else "oval"
            else:
                shape = "square" if width == height else "rect"
            expected = {
                "left": left,
                "top": top,
                "width": width,
                "height": height,
                "shape": shape,
            }
            if color:
                expected["color"] = color
            self.assertEqual(tables.browse(table_id).floor_plan_layout, expected)
        table = tables.search([("table_number", "=", 902)])
        self.assertEqual(table.floor_plan_layout["shape"], "oval")
        self.assertEqual(table.floor_plan_layout["left"], 102)

    def test_floor_layout(self):
        """background color and image of the floor are in floor_plan_layout"""
        floor = self.env["restaurant.floor"].search([("name", "=", "OU G3 Floor")])
        layout = floor.floor_plan_layout
        self.assertEqual(layout["bgColor"], "#123456")
        attachment = self.env["ir.attachment"].browse(layout["bgImage"]["id"])
        self.assertEqual(attachment.res_model, "restaurant.floor")
        self.assertEqual(attachment.res_id, floor.id)
        self.assertFalse(attachment.res_field)
        self.assertTrue(attachment.raw)

    def test_config_flags(self):
        """iface_printbill and set_tip_after_payment moved to point_of_sale"""
        config = self.env.ref("pos_restaurant.pos_config_main_restaurant")
        self.assertTrue(config.set_tip_after_payment)
        self.assertFalse(config.iface_printbill)
