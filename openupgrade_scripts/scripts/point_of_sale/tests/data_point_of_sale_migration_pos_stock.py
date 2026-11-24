env = locals().get("env")
# pos.pack.operation.lot and the stock side of point_of_sale move to the new
# pos_stock module in 20.0
order = env["pos.order"].search([("state", "in", ("paid", "done"))], limit=1)
line = order.lines[:1]
env["pos.pack.operation.lot"].create(
    {"pos_order_line_id": line.id, "lot_name": "OU-G3-LOT-1"}
)
picking_type = env.ref("stock.picking_type_out")
env["stock.picking"].create(
    {
        "picking_type_id": picking_type.id,
        "location_id": picking_type.default_location_src_id.id,
        "location_dest_id": env.ref("stock.stock_location_customers").id,
        "origin": "OU-G3 POS picking",
        "pos_order_id": order.id,
        "pos_session_id": order.session_id.id,
    }
)
config = env.ref("point_of_sale.pos_config_main")
config.write({"ship_later": True, "picking_policy": "one"})
config.company_id.point_of_sale_update_stock_quantities = "real"
env.flush_all()
env.cr.commit()
