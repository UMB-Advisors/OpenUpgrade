env = locals().get("env")
partner = env["res.partner"].create(
    {"name": "OU v19 portal partner", "email": "ou.v19.portal@example.com"}
)
env["res.users"].create(
    {
        "name": "OU v19 portal partner",
        "login": "ou_v19_portal_user",
        "partner_id": partner.id,
        "group_ids": [(6, 0, [env.ref("base.group_portal").id])],
    }
)
order = env["sale.order"].create(
    {
        "partner_id": partner.id,
        "client_order_ref": "OU v19 portal order",
        "order_line": [(0, 0, {"product_id": env.ref("product.product_product_4").id})],
    }
)
order.action_quotation_sent()
invoice = env["account.move"].create(
    {
        "move_type": "out_invoice",
        "partner_id": partner.id,
        "ref": "OU v19 portal invoice",
        "invoice_line_ids": [(0, 0, {"name": "OU v19 line", "price_unit": 100.0})],
    }
)
invoice.action_post()
env.cr.execute(
    "CREATE TABLE ou_v19_portal_token (model varchar, res_id int, token varchar)"
)
for record in (order, invoice):
    env.cr.execute(
        "INSERT INTO ou_v19_portal_token VALUES (%s, %s, %s)",
        (record._name, record.id, record._portal_ensure_token()),
    )
env.cr.commit()
