# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from openupgradelib import openupgrade
from psycopg2 import sql

_logger = logging.getLogger(__name__)

# hr_work_entry_type column: the 19.0 hr.leave.type merged into the row
LEAVE_TYPE_ID = openupgrade.get_legacy_name("leave_type_id")

# 19.0 hr_work_entry_holidays data, for databases without hr_work_entry (20.0 installs
# it before hr_holidays): leave type, work entry type of 20.0
_standard_types = """
    leave_type_compensatory_days generic_work_entry_type_compensatory
    leave_type_unpaid generic_work_entry_type_unpaid_leave
    leave_type_sick_time_off generic_work_entry_type_sick_leave
    leave_type_paid_time_off generic_work_entry_type_legal_leave
    l10n_be_leave_type_small_unemployment l10n_be_work_entry_type_small_unemployment
    l10n_be_leave_type_maternity l10n_be_work_entry_type_maternity
    l10n_be_leave_type_unpredictable l10n_be_work_entry_type_unpredictable
    l10n_be_leave_type_training l10n_be_work_entry_type_training_time_off
    l10n_be_leave_type_extra_legal l10n_be_work_entry_type_extra_legal
    l10n_be_leave_type_european l10n_be_work_entry_type_european
    l10n_be_leave_type_credit_time l10n_be_work_entry_type_credit_time
    l10n_be_leave_type_strike l10n_be_work_entry_type_strike
    l10n_be_leave_type_sick_leave_without_certificate generic_work_entry_type_sick_leave
    l10n_ch_swissdec_unpaid_lt l10n_ch_swissdec_unpaid_wt
    l10n_ch_swissdec_illness_lt l10n_ch_swissdec_illness_wt
    l10n_ch_swissdec_accident_lt l10n_ch_swissdec_accident_wt
    l10n_ch_swissdec_maternity_lt l10n_ch_swissdec_maternity_wt
    l10n_ch_swissdec_military_lt l10n_ch_swissdec_military_wt
    l10n_ch_swissdec_interruption_of_work_lt l10n_ch_swissdec_interruption_wt
    l10n_eg_leave_type_paid_sick_time_off l10n_eg_work_entry_type_paid_sick_leave
    l10n_eg_leave_type_sick_leave_75 l10n_eg_work_entry_type_sick_leave_75
    l10n_eg_leave_type_sick_leave_unpaid l10n_eg_work_entry_type_sick_leave_unpaid
    l10n_hk_leave_type_annual_leave generic_work_entry_type_legal_leave
    l10n_hk_leave_type_compensation_leave generic_work_entry_type_compensatory
    l10n_hk_leave_type_sick_leave generic_work_entry_type_sick_leave
    l10n_hk_leave_type_sick_leave_80 l10n_hk_work_entry_type_sick_leave_80
    l10n_hk_leave_type_unpaid_leave generic_work_entry_type_unpaid_leave
    l10n_hk_leave_type_marriage_leave l10n_hk_work_entry_type_marriage_leave
    l10n_hk_leave_type_maternity_leave l10n_hk_work_entry_type_maternity_leave
    l10n_hk_leave_type_maternity_leave_80 l10n_hk_work_entry_type_maternity_leave_80
    l10n_hk_leave_type_paternity_leave l10n_hk_work_entry_type_paternity_leave
    l10n_hk_leave_type_paternity_leave_80 l10n_hk_work_entry_type_paternity_leave_80
    l10n_hk_leave_type_compassionate_leave l10n_hk_work_entry_type_compassionate_leave
    l10n_hk_leave_type_examination_leave l10n_hk_work_entry_type_examination_leave
    l10n_id_leave_type_annual_leave generic_work_entry_type_legal_leave
    l10n_id_leave_type_sick_leave generic_work_entry_type_sick_leave
    l10n_id_leave_type_unpaid_leave generic_work_entry_type_unpaid_leave
    l10n_id_leave_type_marriage_leave l10n_id_work_entry_type_marriage_leave
    l10n_id_leave_type_maternity_leave l10n_id_work_entry_type_maternity_leave
    l10n_id_leave_type_paternity_leave l10n_id_work_entry_type_paternity_leave
    l10n_id_leave_type_bereavement_leave l10n_id_work_entry_type_bereavement_leave
    l10n_jo_leave_type_unpaid_sick l10n_jo_work_entry_type_sick_leave_unpaid
    l10n_lu_leave_type_situational_unemployment
        l10n_lu_work_entry_type_situational_unemployment
    l10n_mx_leave_type_work_risk_imss l10n_mx_work_entry_type_work_risk_imss
    l10n_mx_leave_type_maternity_imss l10n_mx_work_entry_type_maternity_imss
    l10n_mx_leave_type_disability_due_to_illness_imss
        l10n_mx_work_entry_type_disability_due_to_illness_imss
    l10n_sa_leave_type_sick_leave_75 l10n_sa_work_entry_type_sick_leave_75
    l10n_sa_leave_type_sick_leave_0 l10n_sa_work_entry_type_sick_leave_0
    l10n_sa_leave_type_maternity l10n_sa_work_entry_type_maternity
    l10n_sa_leave_type_emergency l10n_sa_work_entry_type_emergency
    l10n_sk_leave_type_maternity l10n_sk_work_entry_type_maternity
    l10n_pl_leave_type_sick_leave l10n_pl_work_entry_type_sick_leave
"""

_renamed_fields = [
    (
        "hr.leave.accrual.level",
        "hr_leave_accrual_level",
        "postpone_max_days",
        "max_carriedover_duration",
    ),
    (
        "hr.leave.allocation",
        "hr_leave_allocation",
        "yearly_accrued_amount",
        "yearly_accrued_days",
    ),
    (
        "hr.leave.allocation",
        "hr_leave_allocation",
        "expiring_carryover_days",
        "previous_carryover_number_of_days",
    ),
]


def _leave_type_targets(env):
    """Fill the temporary table ou_leave_type_target with the work entry type of each
    leave type in 19.0: the one of hr_work_entry_holidays if it was installed, else
    the one of the standard data."""
    cr = env.cr
    cr.execute("CREATE TEMPORARY TABLE ou_leave_type_target (lt_id int, we_id int)")
    if openupgrade.column_exists(cr, "hr_leave_type", "work_entry_type_id"):
        cr.execute(
            """
            INSERT INTO ou_leave_type_target
            SELECT id, work_entry_type_id FROM hr_leave_type
            WHERE work_entry_type_id IS NOT NULL
            """
        )
        return
    names = _standard_types.split()
    cr.execute(
        """
        INSERT INTO ou_leave_type_target
        SELECT lt.res_id, we.res_id
        FROM unnest(%s::text[], %s::text[]) AS m(lt_name, we_name)
        JOIN ir_model_data lt
            ON lt.module = 'hr_holidays' AND lt.name = m.lt_name
            AND lt.model = 'hr.leave.type'
        JOIN ir_model_data we
            ON we.module = 'hr_work_entry' AND we.name = m.we_name
            AND we.model = 'hr.work.entry.type'
        """,
        (names[0::2], names[1::2]),
    )


def merge_leave_types(env):
    """hr.leave.type is merged into hr.work.entry.type. Each leave type takes over the
    work entry type it was linked to, when that type has the same country and no other
    leave type took it first (sequence, id); every other leave type gets a work entry
    type of its own, a copy of the linked one if any, with a unique code.
    The references to the leave types move to the work entry types."""
    cr = env.cr
    _leave_type_targets(env)
    openupgrade.logged_query(
        cr,
        sql.SQL("ALTER TABLE hr_work_entry_type ADD COLUMN {} int").format(
            sql.Identifier(LEAVE_TYPE_ID)
        ),
    )
    openupgrade.logged_query(
        cr,
        f"""
        UPDATE hr_work_entry_type we SET "{LEAVE_TYPE_ID}" = sub.lt_id
        FROM (
            SELECT t.we_id, t.lt_id, row_number() OVER (
                PARTITION BY t.we_id ORDER BY lt.sequence, lt.id) AS rank
            FROM ou_leave_type_target t
            JOIN hr_leave_type lt ON lt.id = t.lt_id
            JOIN hr_work_entry_type we ON we.id = t.we_id
            WHERE lt.country_id IS NOT DISTINCT FROM we.country_id
        ) sub
        WHERE sub.rank = 1 AND we.id = sub.we_id
        """,
    )
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO hr_work_entry_type (
            name, code, display_code, external_code, color, sequence, active,
            country_id, count_as, amount_rate, resource_calendar_selectable,
            create_uid, create_date, write_uid, write_date, "{LEAVE_TYPE_ID}")
        SELECT lt.name, COALESCE(we.code, 'LEAVE') || '_' || lt.id, we.display_code,
            we.external_code, lt.color, lt.sequence, lt.active, lt.country_id,
            CASE WHEN lt.time_type = 'other' THEN 'working_time' ELSE 'absence' END,
            COALESCE(we.amount_rate, 1.0), lt.time_type = 'other', lt.create_uid,
            lt.create_date, lt.write_uid, lt.write_date, lt.id
        FROM hr_leave_type lt
        LEFT JOIN ou_leave_type_target t ON t.lt_id = lt.id
        LEFT JOIN hr_work_entry_type we ON we.id = t.we_id
        WHERE NOT EXISTS (
            SELECT 1 FROM hr_work_entry_type we2 WHERE we2."{LEAVE_TYPE_ID}" = lt.id)
        ORDER BY lt.id
        """,
    )
    # the leave type decides what the merged type is in time off
    cr.execute(
        sql.SQL(
            """
            SELECT we.code, lt.name->>'en_US', we.count_as
            FROM hr_work_entry_type we
            JOIN hr_leave_type lt ON lt.id = we.{leave_type_id}
            WHERE we.count_as IS DISTINCT FROM
                CASE WHEN lt.time_type = 'other' THEN 'working_time' ELSE 'absence' END
            """
        ).format(leave_type_id=sql.Identifier(LEAVE_TYPE_ID))
    )
    for code, name, count_as in cr.fetchall():
        _logger.warning(
            "Work entry type %s counted as %s takes the kind of time off of leave "
            "type %s",
            code,
            count_as,
            name,
        )
    # resource_calendar_selectable is stored, computed from count_as: where count_as
    # changes here, recompute it; elsewhere keep it (the data may set it explicitly)
    openupgrade.logged_query(
        cr,
        f"""
        UPDATE hr_work_entry_type we
        SET name = lt.name, sequence = lt.sequence, color = lt.color,
            active = lt.active,
            count_as = CASE WHEN lt.time_type = 'other' THEN 'working_time'
                ELSE 'absence' END,
            resource_calendar_selectable = CASE
                WHEN we.count_as IS DISTINCT FROM CASE
                    WHEN lt.time_type = 'other' THEN 'working_time' ELSE 'absence' END
                THEN lt.time_type = 'other'
                ELSE we.resource_calendar_selectable END
        FROM hr_leave_type lt
        WHERE lt.id = we."{LEAVE_TYPE_ID}"
        """,
    )
    # as _check_code_unicity, which searches active types only
    cr.execute(
        """
        SELECT code, country_id FROM hr_work_entry_type WHERE active
        GROUP BY code, country_id HAVING count(*) > 1
        """
    )
    duplicates = cr.fetchall()
    if duplicates:
        raise ValueError(f"Duplicate work entry type codes: {duplicates}")
    _merge_references(env)


def _merge_references(env):
    """What openupgrade.merge_models does; it cannot run on 20.0 yet, where
    get_many2one_references returns NULL for the model id column of most fields."""
    cr = env.cr
    for table, model_column, res_id_column in (
        ("ir_model_data", "model", "res_id"),
        ("ir_attachment", "res_model", "res_id"),
        ("mail_message", "model", "res_id"),
        ("mail_followers", "res_model", "res_id"),
        ("mail_activity", "res_model", "res_id"),
    ):
        openupgrade.logged_query(
            cr,
            f"""
            UPDATE {table} t SET {model_column} = 'hr.work.entry.type',
                {res_id_column} = we.id
            FROM hr_work_entry_type we
            WHERE t.{model_column} = 'hr.leave.type'
                AND we."{LEAVE_TYPE_ID}" = t.{res_id_column}
            """,
        )
    openupgrade.logged_query(
        cr,
        """
        UPDATE mail_activity SET res_model_id = (
            SELECT id FROM ir_model WHERE model = 'hr.work.entry.type')
        WHERE res_model = 'hr.work.entry.type'
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE ir_filters SET model_id = 'hr.work.entry.type'
        WHERE model_id = 'hr.leave.type'
        """,
    )


def leave_type_references(env):
    """The many2one to hr.leave.type become work_entry_type_id (required on time off
    and allocations, computed on allocations if left empty)."""
    for model, table, old in (
        ("hr.leave", "hr_leave", "holiday_status_id"),
        ("hr.leave.allocation", "hr_leave_allocation", "holiday_status_id"),
        ("hr.leave.accrual.plan", "hr_leave_accrual_plan", "time_off_type_id"),
    ):
        openupgrade.add_columns(
            env, [(model, "work_entry_type_id", "many2one", None, table)]
        )
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE {table} t SET work_entry_type_id = we.id
            FROM hr_work_entry_type we
            WHERE we."{LEAVE_TYPE_ID}" = t.{old}
            """,
        )


def hr_leave_request_duration(env):
    """request_unit_half/hours become request_duration, with the values that 20.0
    allows (a half day only when the request is one half of one day)."""
    openupgrade.add_columns(
        env, [("hr.leave", "request_duration", "selection", None, "hr_leave")]
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE hr_leave SET request_duration = CASE
            WHEN request_unit_hours THEN 'specific'
            WHEN request_unit_half AND request_date_from = request_date_to
                AND request_date_from_period = request_date_to_period
                THEN request_date_from_period
            ELSE 'full' END
        """,
    )


def hr_leave_allocation_accrual(env):
    """19.0 lastcall is the last accrual, actual_lastcall the last accrual event; in
    20.0 they are last_accrual and lastcall."""
    openupgrade.add_columns(
        env,
        [("hr.leave.allocation", "last_accrual", "date", None, "hr_leave_allocation")],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE hr_leave_allocation
        SET last_accrual = lastcall, lastcall = COALESCE(actual_lastcall, lastcall)
        WHERE lastcall IS NOT NULL OR actual_lastcall IS NOT NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    merge_leave_types(env)
    leave_type_references(env)
    hr_leave_request_duration(env)
    openupgrade.rename_fields(env, _renamed_fields)
    hr_leave_allocation_accrual(env)
