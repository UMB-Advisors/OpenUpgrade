# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def product_product_hs_code_country_of_origin(env):
    """
    hs_code and country_of_origin were stored on product.template in v19 and are
    stored on product.product in v20 (the template only shows the value of a single
    variant). Give every variant the value of its template.
    """
    if openupgrade.column_exists(env.cr, "product_product", "hs_code"):
        return
    openupgrade.add_columns(
        env,
        [
            ("product.product", "hs_code", "char", None, "product_product"),
            (
                "product.product",
                "country_of_origin",
                "many2one",
                None,
                "product_product",
            ),
        ],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE product_product product
        SET hs_code = template.hs_code, country_of_origin = template.country_of_origin
        FROM product_template template
        WHERE template.id = product.product_tmpl_id
            AND (template.hs_code IS NOT NULL OR template.country_of_origin IS NOT NULL)
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    product_product_hs_code_country_of_origin(env)
