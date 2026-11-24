# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _purchase_alternative(env):
    """Alternative RFQs (purchase.order.group) move to the new module
    purchase_alternative, which v20 installs from the Purchase settings and not
    automatically. Install it when v19 used them: the 'Purchase Alternatives'
    setting was on, a user was in its group directly, or alternatives exist.
    Its install takes the model and the fields"""
    env.cr.execute(
        """
        SELECT 1 FROM purchase_order_group
        UNION ALL
        SELECT 1 FROM ir_model_data imd
        WHERE imd.model = 'res.groups'
            AND imd.module = 'purchase_requisition'
            AND imd.name = 'group_purchase_alternatives'
            AND (
                EXISTS (
                    SELECT FROM res_groups_implied_rel rel WHERE rel.hid = imd.res_id
                )
                OR EXISTS (
                    SELECT FROM res_groups_users_rel rel WHERE rel.gid = imd.res_id
                )
            )
        LIMIT 1
        """
    )
    if not env.cr.fetchone():
        return
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE ir_module_module SET state = 'to install'
        WHERE name = 'purchase_alternative' AND state = 'uninstalled'
        """,
    )


def _drop_warning_relations(env):
    """The relation tables of the v19 warning wizard keep their names in
    purchase.alternative.warning, with other column names: drop them (wizard
    data), or installing purchase_alternative fails on their foreign keys"""
    for table in (
        "warning_purchase_order_rel",
        "warning_purchase_order_alternative_rel",
    ):
        openupgrade.logged_query(env.cr, f"DROP TABLE IF EXISTS {table}")


@openupgrade.migrate()
def migrate(env, version):
    _drop_warning_relations(env)
    openupgrade.rename_fields(
        env,
        [
            (
                "purchase.requisition.line",
                "purchase_requisition_line",
                "product_uom_id",
                "uom_id",
            )
        ],
    )
    _purchase_alternative(env)
