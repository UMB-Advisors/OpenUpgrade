# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# sale orders that belong to exactly one repair order; an invoice or a sale line of a
# sale order shared by several repair orders can't be given to one of them
_SINGLE_REPAIR_ORDERS = """
    SELECT sale_order_id, min(id) AS repair_id
    FROM repair_order
    WHERE sale_order_id IS NOT NULL
    GROUP BY sale_order_id
    HAVING count(*) = 1
"""


def _fill_repair_service_lines(env):
    """
    v19 has no service lines on a repair order: services were added on the sale order
    created from it (repair.order#action_create_sale_order). Turn the service lines of
    such a sale order into service lines of its repair order, linked to the sale line,
    as v20 creates them. A sale order that created its repair order (sale_order_line_id)
    is left alone: v20 doesn't add its other lines to the repair order either.
    Plain SQL: the ORM would create a second sale line for each service line.
    """
    cr = env.cr
    conditions = ""
    for column in ("is_downpayment", "is_delivery"):
        if openupgrade.column_exists(cr, "sale_order_line", column):
            conditions += f" AND sol.{column} IS NOT TRUE"
    openupgrade.logged_query(
        cr, "ALTER TABLE repair_service_line ADD COLUMN ou_sale_line_id INTEGER"
    )
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO repair_service_line (
            repair_id, product_id, uom_id, quantity, sequence, ou_sale_line_id,
            create_uid, create_date, write_uid, write_date
        )
        SELECT ro.id, sol.product_id, COALESCE(sol.product_uom_id, pt.uom_id),
            sol.product_uom_qty, COALESCE(sol.sequence, 10), sol.id,
            sol.create_uid, sol.create_date, sol.write_uid, sol.write_date
        FROM sale_order_line sol
        JOIN ({_SINGLE_REPAIR_ORDERS}) single ON single.sale_order_id = sol.order_id
        JOIN repair_order ro
            ON ro.id = single.repair_id AND ro.sale_order_line_id IS NULL
        JOIN product_product pp ON pp.id = sol.product_id
        JOIN product_template pt ON pt.id = pp.product_tmpl_id
        WHERE pt.type = 'service'
            AND COALESCE(pt.service_tracking, 'no') != 'repair'
            AND sol.display_type IS NULL
            AND sol.repair_service_line_id IS NULL
            AND NOT EXISTS (SELECT FROM stock_move sm WHERE sm.sale_line_id = sol.id)
            {conditions}
        ORDER BY sol.id
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE sale_order_line sol
        SET repair_service_line_id = rsl.id
        FROM repair_service_line rsl
        WHERE rsl.ou_sale_line_id = sol.id
        """,
    )
    openupgrade.logged_query(
        cr, "ALTER TABLE repair_service_line DROP COLUMN ou_sale_line_id"
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE account_move_line aml
        SET repair_service_line_id = sol.repair_service_line_id
        FROM sale_order_line_invoice_rel rel
        JOIN sale_order_line sol ON sol.id = rel.order_line_id
        WHERE aml.id = rel.invoice_line_id
            AND sol.repair_service_line_id IS NOT NULL
            AND aml.repair_service_line_id IS NULL
        """,
    )


def _fill_invoice_repair_order(env):
    """
    repair.order#invoice_ids is stored as account.move#repair_order_id, which the ORM
    doesn't compute for existing invoices. Link an invoice to a repair order when the
    repair orders of all the sale orders it bills are that one repair order: an invoice
    that also bills a sale order of other repair orders belongs to none of them. This is
    stricter than the compute, where every repair order takes all the invoices of its
    sale order and an invoice ends up on whichever repair order is written last.
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_move am
        SET repair_order_id = link.repair_id
        FROM (
            SELECT aml.move_id, min(ro.id) AS repair_id
            FROM sale_order_line_invoice_rel rel
            JOIN account_move_line aml ON aml.id = rel.invoice_line_id
            JOIN sale_order_line sol ON sol.id = rel.order_line_id
            LEFT JOIN repair_order ro ON ro.sale_order_id = sol.order_id
            GROUP BY aml.move_id
            HAVING count(DISTINCT ro.id) = 1
        ) link
        WHERE am.id = link.move_id AND am.repair_order_id IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _fill_repair_service_lines(env)
    _fill_invoice_repair_order(env)
