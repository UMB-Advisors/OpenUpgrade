# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_billable_type_keys = [
    ("billable_fixed", "02_billable_fixed"),
    ("billable_time", "04_billable_time"),
    ("billable_milestones", "06_billable_milestones"),
    ("billable_manual", "08_billable_manual"),
    ("non_billable", "09_non_billable"),
]


def _fill_reinvoice_move_id(env):
    """
    The invoice of a timesheet moved from timesheet_invoice_id to sale's new
    reinvoice_move_id. Without it, v20 sees invoiced timesheets as not invoiced: they
    can be edited and are invoiced again.
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_analytic_line
        SET reinvoice_move_id = timesheet_invoice_id
        WHERE timesheet_invoice_id IS NOT NULL
            AND reinvoice_move_id IS NULL
        """,
    )


def _fill_product_id(env):
    """
    product_id of a timesheet is now computed from its sales order item. Existing
    timesheets are not recomputed, so apply the compute's rule to them.
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_analytic_line line
        SET product_id = sol.product_id
        FROM sale_order_line sol
        WHERE sol.id = line.so_line
            AND line.project_id IS NOT NULL
            AND line.product_id IS NULL
        """,
    )


def _saved_filters(env):
    """
    Saved filters, groupings and exports name the removed fields: point them to
    the v20 fields, and give the timesheet billing types their v20 keys. The four
    generic v19 types (timesheet_revenues, service_revenues, other_revenues,
    other_costs) have no single v20 key and are left as they are.
    """
    openupgrade.rename_field_references(
        env,
        [
            ("account.analytic.line", "timesheet_invoice_id", "reinvoice_move_id"),
            ("account.analytic.line", "timesheet_invoice_type", "billable_type"),
        ],
    )
    for old, new in _billable_type_keys:
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE ir_filters
            SET domain = regexp_replace(domain, %(old)s, %(new)s, 'g')
            WHERE model_id = 'account.analytic.line'
                AND domain ~ 'billable_type' AND domain ~ %(old)s
            """,
            {"old": rf"""(['"]){old}(['"])""", "new": rf"\1{new}\2"},
        )


@openupgrade.migrate()
def migrate(env, version):
    _fill_reinvoice_move_id(env)
    _fill_product_id(env)
    _saved_filters(env)
