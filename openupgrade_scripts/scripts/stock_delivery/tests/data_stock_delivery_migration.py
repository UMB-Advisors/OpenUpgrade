env = locals().get("env")
belgium = env.ref("base.be")
size = env["product.attribute"].create(
    {
        "name": "OpenUpgrade v20 size",
        "value_ids": [(0, 0, {"name": "S"}), (0, 0, {"name": "L"})],
    }
)
env["product.template"].create(
    {
        "name": "OpenUpgrade v20 hs single",
        "hs_code": "0901.21",
        "country_of_origin": belgium.id,
    }
)
env["product.template"].create(
    {
        "name": "OpenUpgrade v20 hs multi",
        "hs_code": "6109.10",
        "country_of_origin": belgium.id,
        "attribute_line_ids": [
            (0, 0, {"attribute_id": size.id, "value_ids": [(6, 0, size.value_ids.ids)]})
        ],
    }
)
# a pickup point address and its order, as v19 sale.order#_action_confirm() leaves them
customer = env["res.partner"].create({"name": "OpenUpgrade v20 pickup customer"})
pickup = env["res.partner"].create(
    {
        "name": "OpenUpgrade v20 pickup point",
        "parent_id": customer.id,
        "type": "delivery",
        "street": "Rue de la Loi 1",
        "city": "Brussels",
        "zip": "1000",
        "country_id": belgium.id,
        "is_pickup_location": True,
    }
)
env["sale.order"].create(
    {
        "partner_id": customer.id,
        "partner_shipping_id": pickup.id,
        "carrier_id": env["delivery.carrier"].search([], limit=1).id,
        "pickup_location_data": {
            "id": "OU20-PICKUP",
            "name": "OpenUpgrade v20 pickup point",
            "street": "Rue de la Loi 1",
            "city": "Brussels",
            "zip_code": "1000",
            "country_code": "BE",
            "state": "",
        },
    }
)
carrier_a, carrier_b = env["delivery.carrier"].search([], order="id", limit=2)
storable = env["product.product"].create(
    {"name": "OpenUpgrade v20 pickup product", "is_storable": True, "list_price": 10}
)


def pickup_order(customer, carrier, point_id, street, city, zip_code):
    return env["sale.order"].create(
        {
            "partner_id": customer.id,
            "carrier_id": carrier.id,
            "order_line": [(0, 0, {"product_id": storable.id, "product_uom_qty": 1})],
            "pickup_location_data": {
                "id": point_id,
                "name": f"OpenUpgrade v20 point {point_id}",
                "street": street,
                "city": city,
                "zip_code": zip_code,
                "country_code": "BE",
                "state": "",
            },
        }
    )


# a quotation with a chosen pickup point: v19 has no pickup address for it yet
quotation_customer = env["res.partner"].create(
    {"name": "OpenUpgrade v20 quotation customer", "email": "quote@example.com"}
)
quotation = pickup_order(
    quotation_customer, carrier_a, "OU20-QUOTE", "Meir 1", "Antwerp", "2000"
)
quotation.client_order_ref = str(quotation.amount_total)
assert quotation.partner_shipping_id == quotation_customer
# two confirmed orders of one customer to two pickup points in the same street:
# v19 _action_confirm() gives both the address created for the first one
shared_customer = env["res.partner"].create(
    {"name": "OpenUpgrade v20 shared pickup customer"}
)
for point_id in ("OU20-SHARED-1", "OU20-SHARED-2"):
    pickup_order(
        shared_customer, carrier_a, point_id, "Korenmarkt 1", "Ghent", "9000"
    ).action_confirm()
shared_orders = env["sale.order"].search([("partner_id", "=", shared_customer.id)])
assert len(shared_orders.partner_shipping_id) == 1
assert shared_orders.partner_shipping_id.is_pickup_location
assert shared_orders.picking_ids.partner_id == shared_orders.partner_shipping_id
env.cr.commit()
