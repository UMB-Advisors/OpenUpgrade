# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)

# True in some company: the company's key of the company dependent jsonb column, or,
# without that key, the fallback of v19 fields.Field#get_company_dependent_fallback():
# ir.default#_get_model_defaults() as the superuser in that company (no condition;
# superuser default before any-user, company default before global, lowest id first).
# A template of one company is only read in that company.
_SUBCONTRACTED = """
    product_template.type = 'service'
    AND EXISTS (
        SELECT 1 FROM res_company company
        WHERE company.id = COALESCE(product_template.company_id, company.id)
            AND COALESCE(
                product_template.service_to_purchase -> company.id::text,
                (
                    SELECT d.json_value::jsonb
                    FROM ir_default d
                    JOIN ir_model_fields f ON f.id = d.field_id
                    WHERE f.model = 'product.template'
                        AND f.name = 'service_to_purchase'
                        AND (d.user_id IS NULL OR d.user_id = 1)
                        AND d.condition IS NULL
                        AND (d.company_id IS NULL OR d.company_id = company.id)
                    ORDER BY d.user_id, d.company_id, d.id
                    LIMIT 1
                )
            ) = 'true'::jsonb
    )
"""


def product_template_service_tracking(env):
    """
    The v19 'Subcontract Service' checkbox (service_to_purchase, company dependent)
    is the service_tracking value 'subcontract' in v20, which also needs purchase_ok
    and no reinvoicing (v20 _compute_service_tracking resets it otherwise; v19 cleared
    the checkbox in the same case). v20 has one value for all companies: a service
    subcontracted in any company is subcontracted.
    """
    if not openupgrade.column_exists(env.cr, "product_template", "service_to_purchase"):
        return
    reinvoice = (
        "reinvoice_policy"
        if openupgrade.column_exists(env.cr, "product_template", "reinvoice_policy")
        else "expense_policy"
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE product_template
        SET service_tracking = 'subcontract', purchase_ok = TRUE
        WHERE {_SUBCONTRACTED}
            AND COALESCE(service_tracking, 'no') = 'no'
            AND COALESCE({reinvoice}, 'no') = 'no'
        """,
    )
    env.cr.execute(
        f"""
        SELECT id FROM product_template
        WHERE {_SUBCONTRACTED} AND service_tracking != 'subcontract'
        ORDER BY id
        """
    )
    skipped = [row[0] for row in env.cr.fetchall()]
    if skipped:
        _logger.warning(
            "Not subcontracted on v20, they create something else on order or are "
            "reinvoiced (product.template ids): %s",
            skipped,
        )


@openupgrade.migrate()
def migrate(env, version):
    product_template_service_tracking(env)
