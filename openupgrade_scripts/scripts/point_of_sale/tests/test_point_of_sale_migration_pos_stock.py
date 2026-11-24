from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPointOfSaleMigrationPosStock(TransactionCase):
    def test_pos_stock_installed(self):
        """pos_stock is new in 20.0 and takes over the stock side of point_of_sale"""
        module = self.env["ir.module.module"].search([("name", "=", "pos_stock")])
        self.assertEqual(module.state, "installed")

    def test_pack_lot_and_picking_kept(self):
        lot = self.env["pos.pack.operation.lot"].search(
            [("lot_name", "=", "OU-G3-LOT-1")]
        )
        self.assertEqual(len(lot), 1)
        self.assertTrue(lot.pos_order_line_id)
        self.assertEqual(lot.order_id, lot.pos_order_line_id.order_id)
        picking = self.env["stock.picking"].search(
            [("origin", "=", "OU-G3 POS picking")]
        )
        self.assertEqual(picking.pos_order_id, lot.order_id)
        self.assertEqual(picking.pos_session_id, lot.order_id.session_id)
        self.assertIn(picking, lot.order_id.picking_ids)

    def test_config_and_company_kept(self):
        config = self.env.ref("point_of_sale.pos_config_main")
        self.assertTrue(config.ship_later)
        self.assertEqual(config.picking_policy, "one")
        self.assertTrue(config.picking_type_id)
        self.assertEqual(
            config.company_id.point_of_sale_update_stock_quantities, "real"
        )

    def test_xmlids_owned_by_pos_stock(self):
        """the model, its fields and its access rights belong to pos_stock"""
        imd = self.env["ir.model.data"]
        self.assertTrue(
            imd.search(
                [
                    ("module", "=", "pos_stock"),
                    ("name", "=", "model_pos_pack_operation_lot"),
                ]
            )
        )
        self.assertTrue(
            imd.search(
                [
                    ("module", "=", "pos_stock"),
                    ("name", "=", "field_pos_config__ship_later"),
                ]
            )
        )
        self.assertFalse(
            imd.search_fetch(
                [
                    ("module", "=", "point_of_sale"),
                    ("model", "in", ("ir.model", "ir.model.fields")),
                    "|",
                    ("name", "=like", "%pos_pack_operation_lot%"),
                    (
                        "name",
                        "in",
                        (
                            "field_pos_config__ship_later",
                            "field_stock_picking__pos_order_id",
                        ),
                    ),
                ],
                ["name"],
            ).mapped("name")
        )
