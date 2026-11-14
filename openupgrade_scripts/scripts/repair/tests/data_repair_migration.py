env = locals().get("env")
Product = env["product.product"]
partner = env["res.partner"].create({"name": "OU v19 repair customer"})


def device(name):
    return Product.create({"name": f"OU v19 {name} device", "type": "consu"})


part = Product.create(
    {"name": "OU v19 repair part", "type": "consu", "invoice_policy": "order"}
)
service = Product.create(
    {"name": "OU v19 repair service", "type": "service", "invoice_policy": "order"}
)
tracked = Product.create(
    {
        "name": "OU v19 repair tracked service",
        "type": "service",
        "service_tracking": "repair",
        "invoice_policy": "order",
    }
)
Repair = env["repair.order"]
# a unit that is not the product's unit
dozen = Repair.create({"product_id": device("dozen").id})
dozen.product_uom = env.ref("uom.product_uom_dozen")
# an order under repair
started = Repair.create({"product_id": device("started").id})
started.action_repair_start()
# a sale order created from its repair order, a service added on the sale order
from_repair = Repair.create(
    {
        "product_id": device("from repair").id,
        "partner_id": partner.id,
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": part.id,
                    "product_uom_qty": 1,
                    "repair_line_type": "add",
                },
            )
        ],
    }
)
from_repair.action_validate()
from_repair.action_create_sale_order()
order = from_repair.sale_order_id
order.order_line = [(0, 0, {"product_id": service.id, "product_uom_qty": 2})]
order.action_confirm()
order._create_invoices()
# a sale order that creates its repair order, and one that creates two
for name, lines in [
    ("from sale", [tracked, service]),
    ("two repairs", [tracked, tracked]),
]:
    order = env["sale.order"].create(
        {
            "partner_id": partner.id,
            "client_order_ref": f"OU v19 {name}",
            "order_line": [
                (0, 0, {"product_id": p.id, "product_uom_qty": 1}) for p in lines
            ],
        }
    )
    order.action_confirm()
    order._create_invoices()
# one invoice for the sale order of one repair order and the sale order of two
grouped = Repair.create(
    {
        "product_id": device("grouped").id,
        "partner_id": partner.id,
        "move_ids": [
            (
                0,
                0,
                {
                    "product_id": part.id,
                    "product_uom_qty": 1,
                    "repair_line_type": "add",
                },
            )
        ],
    }
)
grouped.action_validate()
grouped.action_create_sale_order()
grouped_two = env["sale.order"].create(
    {
        "partner_id": partner.id,
        "client_order_ref": "OU v19 grouped two repairs",
        "order_line": [
            (0, 0, {"product_id": tracked.id, "product_uom_qty": 1}) for _i in range(2)
        ],
    }
)
orders = grouped.sale_order_id | grouped_two
orders.action_confirm()
orders._create_invoices()
env.cr.commit()
