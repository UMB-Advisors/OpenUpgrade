import json

env = locals().get("env")

website = env.ref("website.default_website")
ids = {}

# base units: website.base.unit moves to product
unit = env["website.base.unit"].create({"name": "OU unit"})
unit_product = env["product.template"].create(
    {"name": "OU unit product", "is_published": True}
)
unit_product.product_variant_id.write({"base_unit_id": unit.id, "base_unit_count": 2})
uom_user = env["res.users"].create(
    {
        "name": "OU uom user",
        "login": "ou_uom_user",
        "group_ids": [
            (4, env.ref("base.group_user").id),
            (4, env.ref("website_sale.group_show_uom_price").id),
            (4, env.ref("sales_team.group_sale_salesman").id),
        ],
    }
)
for xmlid in (
    "website_sale.group_show_uom_price",
    "website_sale.base_unit_action",
    "website_payment.s_donation_000_scss",
    "website_sale.model_website_base_unit",
    "website_sale.ir_cron_send_availability_email",
    "website_sale_wishlist.product_wishlist",
):
    ids[xmlid] = env.ref(xmlid).id

# extra image of one variant
attribute = env["product.attribute"].create(
    {
        "name": "OU colour",
        "value_ids": [(0, 0, {"name": "OU red"}), (0, 0, {"name": "OU blue"})],
    }
)
variant_template = env["product.template"].create(
    {
        "name": "OU variant product",
        "attribute_line_ids": [
            (
                0,
                0,
                {
                    "attribute_id": attribute.id,
                    "value_ids": [(6, 0, attribute.value_ids.ids)],
                },
            )
        ],
    }
)
red = variant_template.product_variant_ids.filtered(
    lambda p: p.product_template_attribute_value_ids.name == "OU red"
)
env["product.image"].create({"name": "OU red image", "product_variant_id": red.id})
env["product.image"].create(
    {"name": "OU template image", "product_tmpl_id": variant_template.id}
)

# documents shown on the product page
for name, shown, attached in (
    ("OU shown doc", True, "hidden"),
    ("OU shown quote doc", True, "quotation"),
    ("OU quote doc", False, "quotation"),
    ("OU shown inside doc", True, "hidden"),
):
    env["product.document"].create(
        {
            "name": name,
            "raw": b"OU",
            "res_model": "product.template",
            "res_id": unit_product.id,
            "shown_on_product_page": shown,
            "attached_on_sale": attached,
        }
    )

if env["ir.module.module"].search([("name", "=", "sale_pdf_quote_builder")]).state == (
    "installed"
):
    # 'inside' is a sale_pdf_quote_builder value; SQL skips its PDF-only constraint
    env.cr.execute(
        "UPDATE product_document SET attached_on_sale = 'inside' WHERE id IN %s",
        (
            tuple(
                env["product.document"]
                .search([("name", "=", "OU shown inside doc")])
                .ids
            ),
        ),
    )

# website settings that v20 renames or replaces
website.write(
    {
        "prevent_zero_price_sale": True,
        "send_abandoned_cart_email": True,
        "contact_us_button_url": "/ou-contact",
        "salesperson_id": uom_user.id,
        "cart_recovery_mail_template_id": env.ref(
            "website_sale.mail_template_sale_cart_recovery"
        ).id,
    }
)
env.cr.execute(
    "UPDATE website SET show_line_subtotals_tax_selection = NULL WHERE id = %s",
    (website.id,),
)

# shop page options per category: titles all on, descriptions all off, centring mixed
categories = env["product.public.category"].search([])
categories |= env["product.public.category"].create({"name": "OU category"})
categories.write({"show_category_title": True, "show_category_description": False})
categories[:1].align_category_content = True

# merged modules: wishlist and comparison
env["product.wishlist"].create(
    {
        "partner_id": env.ref("base.partner_admin").id,
        "product_id": unit_product.product_variant_id.id,
        "website_id": website.id,
    }
)
attribute.category_id = env["product.attribute.category"].create({"name": "OU specs"})

# the v19 abandoned cart cron becomes the v20 back-in-stock cron: give it a schedule
# of its own, and the v19 back-in-stock cron (website_sale_stock) another one
env.ref("website_sale.ir_cron_send_availability_email").write(
    {"interval_number": 3, "interval_type": "weeks", "priority": 7}
)
stock_cron = env.ref("website_sale_stock.ir_cron_send_availability_email", False)
ids["website_sale_stock"] = bool(stock_cron)
if stock_cron:
    stock_cron.write(
        {
            "active": False,
            "interval_number": 2,
            "interval_type": "days",
            "user_id": uom_user.id,
        }
    )

# published records without a publish date: a delivery method and a checkout step
carrier = env["delivery.carrier"].create(
    {
        "name": "OU carrier",
        "product_id": env["product.product"]
        .create({"name": "OU carrier product", "type": "service"})
        .id,
        "is_published": True,
    }
)
ids["carrier"] = carrier.id
ids["checkout_step"] = (
    env["website.checkout.step"].search([("is_published", "=", True)], limit=1).id
)

# website orders
order = env["sale.order"].create(
    {"partner_id": env.ref("base.partner_admin").id, "website_id": website.id}
)
ids["order"] = order.id

env["ir.config_parameter"].set_param("openupgrade.test.website_sale", json.dumps(ids))
env.cr.commit()
