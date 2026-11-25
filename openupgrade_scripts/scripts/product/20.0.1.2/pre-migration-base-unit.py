# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_renamed_xmlids = [
    ("website_sale.base_unit_action", "product.base_unit_action"),
    ("website_sale.group_show_uom_price", "product.group_show_uom_price"),
]


@openupgrade.migrate()
def migrate(env, version):
    """
    website.base.unit (website_sale) is product.base.unit (product) in v20, with the
    same fields. It has to be renamed before product loads: product creates the new
    table and repoints the base_unit_id foreign keys at it, which fails on the
    existing values or loses the units. Only runs on databases with website_sale.
    """
    if not openupgrade.table_exists(env.cr, "website_base_unit"):
        return
    openupgrade.rename_models(env.cr, [("website.base.unit", "product.base.unit")])
    openupgrade.rename_tables(env.cr, [("website_base_unit", "product_base_unit")])
    # rename_models renames the model and field xmlids but keeps their module
    openupgrade.logged_query(
        env.cr,
        r"""
        UPDATE ir_model_data
        SET module = 'product'
        WHERE module = 'website_sale'
            AND (
                (model = 'ir.model' AND name = 'model_product_base_unit')
                OR (
                    model = 'ir.model.fields'
                    AND name LIKE %s
                )
            )
        """,
        (r"field\_product\_base\_unit\_\_%",),
    )
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
