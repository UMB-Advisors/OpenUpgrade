# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_category_options = (
    "align_category_content",
    "show_category_description",
    "show_category_title",
)


def website_prevent_sale(env):
    """v19 'Hide Add To Cart when price = 0' is v20 prevent_sale for zero_price"""
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE website
        SET prevent_sale = TRUE, prevent_sale_for = 'zero_price'
        WHERE {openupgrade.get_legacy_name("prevent_zero_price_sale")}
        """,
    )


def website_category_options(env):
    """
    The shop page options Show Title, Show Description and Center Content were set
    per category in v19 and are set per website in v20. Carry a value over when
    every category of the website agrees on it; otherwise the v20 default stays.
    """
    for option in _category_options:
        legacy = openupgrade.get_legacy_name(option)
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE website
            SET {option} = agreed.value
            FROM (
                SELECT website.id, bool_and(categ.{legacy}) AS value
                FROM website
                JOIN product_public_category categ
                    ON categ.website_id IS NULL OR categ.website_id = website.id
                GROUP BY website.id
                HAVING bool_and(categ.{legacy}) = bool_or(categ.{legacy})
            ) agreed
            WHERE agreed.id = website.id
            """,
        )


def product_document_shown_on_product_page(env):
    """
    v19 shown_on_product_page was a boolean beside attached_on_sale. v20 has the
    value 'shown_on_product_page', which also shares the document on quotations:
    documents published on the product page get it.
    """
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE product_document
        SET attached_on_sale = 'shown_on_product_page'
        WHERE {openupgrade.get_legacy_name("shown_on_product_page")}
        """,
    )


def product_image_variant(env):
    """
    v19 extra images of a variant hung on product_variant_id. In v20 every image
    belongs to the template, and a variant shows the images whose attribute values
    match its own (variant_image_ids): give each image the template and attribute
    values of its v19 variant.
    """
    variant = openupgrade.get_legacy_name("product_variant_id")
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE product_image image
        SET product_tmpl_id = product.product_tmpl_id
        FROM product_product product
        WHERE product.id = image.{variant}
        """,
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        INSERT INTO product_image_attribute_value_rel
            (product_image_id, product_template_attribute_value_id)
        SELECT image.id, combination.product_template_attribute_value_id
        FROM product_image image
        JOIN product_variant_combination combination
            ON combination.product_product_id = image.{variant}
        ON CONFLICT DO NOTHING
        """,
    )
    env.cr.execute(
        f"""
        SELECT DISTINCT product_tmpl_id FROM product_image
        WHERE {variant} IS NOT NULL AND product_tmpl_id IS NOT NULL
        """
    )
    template_ids = [row[0] for row in env.cr.fetchall()]
    if not template_ids:
        return
    env.invalidate_all()
    images = env["product.image"].search([("product_tmpl_id", "in", template_ids)])
    env.add_to_compute(images._fields["has_attribute_value"], images)
    images.flush_recordset()
    products = (
        env["product.template"]
        .with_context(active_test=False)
        .browse(template_ids)
        .product_variant_ids
    )
    env.add_to_compute(products._fields["variant_image_ids"], products)
    products.flush_recordset()


def published_date(env):
    """
    New publication date of the v20 published mixin. v20 treats a published record
    without it as newly published on its next write; stamp the published ones.
    """
    for table, value in (
        ("product_template", "COALESCE(publish_date, create_date)"),
        ("delivery_carrier", "create_date"),
        ("website_checkout_step", "create_date"),
    ):
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE {table} SET published_date = {value}
            WHERE is_published AND published_date IS NULL
            """,
        )


def availability_cron(env):
    """
    The noupdate changes turn the v19 abandoned cart cron (xmlid
    website_sale.ir_cron_send_availability_email) into the v20 back-in-stock cron,
    but leave its schedule, user and active flag. Give it those of the v19
    back-in-stock cron of website_sale_stock, which is deleted at the end of the
    upgrade, or the v20 defaults when that module was not installed.
    """
    cron = env.ref("website_sale.ir_cron_send_availability_email", False)
    if not cron:
        return
    old = env.ref("website_sale_stock.ir_cron_send_availability_email", False)
    if old and old._name == "ir.cron":
        vals = {
            "active": old.active,
            "interval_number": old.interval_number,
            "interval_type": old.interval_type,
            "user_id": old.user_id.id,
            "nextcall": old.nextcall,
            "priority": old.priority,
        }
    else:
        vals = {
            "active": True,
            "interval_number": 1,
            "interval_type": "hours",
            "user_id": env.ref("base.user_root").id,
            "priority": 5,
        }
    cron.write(dict(vals, failure_count=0, first_failure_date=False))


@openupgrade.migrate()
def migrate(env, version):
    website_prevent_sale(env)
    website_category_options(env)
    product_document_shown_on_product_page(env)
    product_image_variant(env)
    published_date(env)
    openupgrade.load_data(
        env,
        "website_sale",
        "20.0.1.1/noupdate_changes.xml",
        xml_transformation_filename="20.0.1.1/noupdate_changes-transformation.xml",
    )
    availability_cron(env)
    # the v20 abandoned cart cron is new and inactive; v20 enables it per setting
    env["website"]._toggle_abandoned_cart_email_cron()
