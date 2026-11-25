env = locals().get("env")
document = env.ref("sale_pdf_quote_builder.consu_delivery_02_document")
assert document.attached_on_sale == "inside"
env["sale.order"].create(
    {
        "partner_id": env.ref("base.res_partner_2").id,
        "client_order_ref": "OU v19 quote builder order",
        "order_line": [
            (
                0,
                0,
                {
                    "product_id": document.res_id
                    and env["product.template"]
                    .browse(document.res_id)
                    .product_variant_id.id,
                    "product_document_ids": [(6, 0, document.ids)],
                },
            )
        ],
    }
)
env.cr.commit()
