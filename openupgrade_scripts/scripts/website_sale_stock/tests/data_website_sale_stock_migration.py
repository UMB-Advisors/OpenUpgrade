env = locals().get("env")
product = env["product.product"].create(
    {"name": "OpenUpgrade v20 back in stock", "is_storable": True}
)
subscriber = env["res.partner"].create(
    {"name": "OpenUpgrade v20 stock subscriber", "email": "subscriber@example.com"}
)
product.stock_notification_partner_ids = subscriber
# a pickup point address and its order, as v19 sale.order#_action_confirm() leaves them
customer = env["res.partner"].create({"name": "OpenUpgrade v20 wss customer"})
pickup = env["res.partner"].create(
    {
        "name": "OpenUpgrade v20 wss pickup point",
        "parent_id": customer.id,
        "type": "delivery",
        "street": "Grote Markt 1",
        "city": "Antwerp",
        "zip": "2000",
        "country_id": env.ref("base.be").id,
        "is_pickup_location": True,
    }
)
env["sale.order"].create(
    {
        "partner_id": customer.id,
        "partner_shipping_id": pickup.id,
        "carrier_id": env["delivery.carrier"].search([], order="id desc", limit=1).id,
    }
)
# two confirmed orders of one customer to one pickup point with two carriers:
# v19 _action_confirm() gives both the address created for the first one
shared_customer = env["res.partner"].create(
    {"name": "OpenUpgrade v20 wss shared customer"}
)
storable = env["product.product"].create(
    {"name": "OpenUpgrade v20 wss pickup product", "is_storable": True}
)
for carrier in env["delivery.carrier"].search([], order="id", limit=2):
    env["sale.order"].create(
        {
            "partner_id": shared_customer.id,
            "carrier_id": carrier.id,
            "order_line": [(0, 0, {"product_id": storable.id, "product_uom_qty": 1})],
            "pickup_location_data": {
                "id": "OU20-WSS-SHARED",
                "name": "OpenUpgrade v20 wss shared point",
                "street": "Vrijdagmarkt 1",
                "city": "Ghent",
                "zip_code": "9000",
                "country_code": "BE",
                "state": "",
            },
        }
    ).action_confirm()
shared_orders = env["sale.order"].search([("partner_id", "=", shared_customer.id)])
assert len(shared_orders.carrier_id) == 2
assert len(shared_orders.partner_shipping_id) == 1
assert shared_orders.partner_shipping_id.is_pickup_location
env.cr.commit()
