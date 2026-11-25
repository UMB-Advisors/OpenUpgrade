env = locals().get("env")

# a requisition line in dozens of a product sold in units
product = env.ref("product.product_product_8")
assert product.uom_id == env.ref("uom.product_uom_unit")
env["purchase.requisition"].create(
    {
        "reference": "OU requisition",
        "vendor_id": env.ref("base.res_partner_1").id,
        "line_ids": [
            (
                0,
                0,
                {
                    "product_id": product.id,
                    "product_qty": 2,
                    "product_uom_id": env.ref("uom.product_uom_dozen").id,
                },
            )
        ],
    }
)
env.cr.commit()
