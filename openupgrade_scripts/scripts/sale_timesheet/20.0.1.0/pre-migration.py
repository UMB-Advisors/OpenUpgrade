# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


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


@openupgrade.migrate()
def migrate(env, version):
    _fill_reinvoice_move_id(env)
    _fill_product_id(env)
