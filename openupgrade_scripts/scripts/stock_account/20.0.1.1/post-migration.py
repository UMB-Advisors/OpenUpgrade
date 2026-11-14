# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

from odoo import fields

CLOSING_KEY_SUFFIX = ".stock_valuation_closing_ids"


def _state_change_dates(env, move_ids):
    """Create date of the last tracked change of account.move#state, per move."""
    if not openupgrade.table_exists(env.cr, "mail_tracking_value"):
        return {}
    env.cr.execute(
        """
        SELECT DISTINCT ON (message.res_id) message.res_id, tracking.create_date
        FROM mail_tracking_value tracking
        JOIN mail_message message ON message.id = tracking.mail_message_id
        JOIN ir_model_fields field ON field.id = tracking.field_id
        WHERE message.model = 'account.move' AND message.res_id IN %s
            AND field.model = 'account.move' AND field.name = 'state'
        ORDER BY message.res_id, tracking.id DESC
        """,
        (tuple(move_ids),),
    )
    return dict(env.cr.fetchall())


def stock_valuation_closing(env):
    """
    v19 remembered the last stock valuation closing entries of a company in the
    ir.config_parameter '<company id>.stock_valuation_closing_ids'. v20 looks them up
    with account.move#inventory_closing, ordered by closing_datetime. Without this,
    v20 finds no previous closing and the next closing starts from the beginning.

    closing_datetime gets the moment v19 _get_last_closing_date() derived for the
    move: the last state change if it happened on the move's date in the company's
    timezone, else the end of that day.
    """
    env.cr.execute(
        "SELECT id, key, value FROM ir_config_parameter WHERE key LIKE %s",
        ("%" + CLOSING_KEY_SUFFIX,),
    )
    params = env.cr.fetchall()
    for param_id, key, value in params:
        company_id = key[: -len(CLOSING_KEY_SUFFIX)]
        company = env["res.company"]
        if company_id.isdigit():
            company = company.browse(int(company_id)).exists()
        move_ids = [int(i) for i in (value or "").split(",") if i.strip().isdigit()]
        moves = env["account.move"].browse(move_ids).exists() if company else []
        if moves:
            changed = _state_change_dates(env, moves.ids)
            tz_company = company.with_context(tz=company._get_company_tz())
        for move in moves:
            change = changed.get(move.id)
            if (
                change
                and fields.Datetime.context_timestamp(tz_company, change).date()
                == move.date
            ):
                closing_datetime = change
            else:
                closing_datetime = company._to_datetime_upper_bound(move.date)
            openupgrade.logged_query(
                env.cr,
                """
                UPDATE account_move SET inventory_closing = TRUE, closing_datetime = %s
                WHERE id = %s
                """,
                (closing_datetime, move.id),
            )
        openupgrade.logged_query(
            env.cr, "DELETE FROM ir_config_parameter WHERE id = %s", (param_id,)
        )


@openupgrade.migrate()
def migrate(env, version):
    stock_valuation_closing(env)
