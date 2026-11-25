# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_renamed_columns = {
    "website": [("prevent_zero_price_sale", None)],
    "product_image": [("product_variant_id", None)],
    "product_document": [("shown_on_product_page", None)],
    "product_public_category": [
        ("align_category_content", None),
        ("show_category_description", None),
        ("show_category_title", None),
    ],
}

_renamed_fields = [
    ("website", "website", "contact_us_button_url", "contact_us_link_url"),
    ("website", "website", "send_abandoned_cart_email", "send_abandoned_cart_followup"),
]

_renamed_xmlids = [
    ("website_payment.s_donation_000_scss", "website_sale.s_donation_000_scss"),
]


def merged_view_xmlids(env):
    """
    website_sale_wishlist and website_sale_comparison_wishlist both had a view
    product_wishlist: the wishlist page and an extension of it. Whichever module the
    base merge moves first keeps the name; on an xmlid clash it moved the extension,
    so the page got an _openupgrade_ name and is deleted at the end, taking v20's
    page with it. Give the xmlid back to the view the other one extends.
    """
    env.cr.execute(
        """
        SELECT page.id, extension.id, extension.name
        FROM ir_model_data extension
        JOIN ir_ui_view extension_view ON extension_view.id = extension.res_id
        JOIN ir_model_data page ON page.module = extension.module
            AND page.model = extension.model
            AND page.res_id = extension_view.inherit_id
            AND starts_with(page.name, extension.name || '_openupgrade_')
        WHERE extension.module = 'website_sale' AND extension.model = 'ir.ui.view'
        """
    )
    for page_id, extension_id, name in env.cr.fetchall():
        openupgrade.logged_query(
            env.cr,
            "UPDATE ir_model_data SET name = name || '_openupgrade_' || id "
            "WHERE id = %s",
            (extension_id,),
        )
        openupgrade.logged_query(
            env.cr, "UPDATE ir_model_data SET name = %s WHERE id = %s", (name, page_id)
        )


def sale_order_assigned_website(env):
    """New stored compute that mirrors website_id: fill it in SQL"""
    openupgrade.add_fields(
        env,
        [
            (
                "assigned_website_id",
                "sale.order",
                "sale_order",
                "many2one",
                False,
                "website_sale",
            )
        ],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE sale_order
        SET assigned_website_id = website_id
        WHERE website_id IS NOT NULL AND assigned_website_id IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_columns(env.cr, _renamed_columns)
    openupgrade.rename_fields(env, _renamed_fields)
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
    merged_view_xmlids(env)
    # now required; v19 computed 'tax_excluded' for every website
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE website
        SET show_line_subtotals_tax_selection = 'tax_excluded'
        WHERE show_line_subtotals_tax_selection IS NULL
        """,
    )
    sale_order_assigned_website(env)
