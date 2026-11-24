# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# The stock side of point_of_sale is the new auto_install module pos_stock in
# 20.0. pos_stock is installed during the upgrade, so it has no migration
# scripts of its own: the ownership is moved here
_moved_fields = {
    "pos.config": [
        "picking_policy",
        "picking_type_id",
        "route_id",
        "ship_later",
        "warehouse_id",
    ],
    "pos.order": [
        "failed_pickings",
        "picking_count",
        "picking_ids",
        "picking_type_id",
        "shipping_date",
        "stock_reference_ids",
    ],
    "pos.order.line": ["pack_lot_ids"],
    "pos.session": [
        "failed_pickings",
        "picking_count",
        "picking_ids",
        "update_stock_at_closing",
    ],
    "res.company": ["point_of_sale_update_stock_quantities"],
    "stock.picking": ["pos_order_id", "pos_session_id"],
    "stock.picking.type": ["has_stock_reports_to_print"],
    "stock.reference": ["pos_order_ids"],
    "stock.warehouse": ["pos_type_id"],
}


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.update_module_moved_models(
        env.cr, "pos.pack.operation.lot", "point_of_sale", "pos_stock"
    )
    for model, fields in _moved_fields.items():
        openupgrade.update_module_moved_fields(
            env.cr, model, fields, "point_of_sale", "pos_stock"
        )
