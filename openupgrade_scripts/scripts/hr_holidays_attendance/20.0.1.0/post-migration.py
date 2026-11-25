# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from openupgradelib import openupgrade
from psycopg2 import sql

_logger = logging.getLogger(__name__)

LEAVE_TYPE_ID = openupgrade.get_legacy_name("leave_type_id")


def overtime_compensation(env):
    """In 19.0, approved overtime lines compensable as leave made a balance, from which
    leaves and allocations of the types with overtime_deductible were deducted. In 20.0
    time rules credit overtime to allocations of their allocation_type_id, which must
    require an allocation.

    The first deductible type (sequence, id) becomes that type: it now requires an
    allocation, and each employee with a 19.0 balance (overtime lines, deductible
    allocations or deductible leaves) gets an approved allocation of the compensable
    overtime that was not converted into allocations; leaves of that type taken
    from the balance are then taken from the allocation, so that what remains is
    the 19.0 balance, negative included. Each attendance credited is logged as the
    time rules log what they credit, so that editing or deleting it reverses its
    credit, as editing or deleting it in 19.0 changed the balance. The 19.0 default
    rule, if compensable, credits its type.

    Hours reserved by a deductible allocation still to approve (confirm, validate1)
    are taken from the balance as in 19.0; refusing that allocation does not give
    them back, as 20.0 has no overtime balance to restore them to."""
    cr = env.cr
    cr.execute(
        sql.SQL(
            """
            SELECT lt.id, we.id, lt.requires_allocation
            FROM hr_leave_type lt
            JOIN hr_work_entry_type we ON we.{leave_type_id} = lt.id
            WHERE lt.overtime_deductible
            ORDER BY lt.sequence, lt.id
            """
        ).format(leave_type_id=sql.Identifier(LEAVE_TYPE_ID))
    )
    types = cr.fetchall()
    if not types:
        return
    leave_type_id, type_id, requires_allocation = types[0]
    if len(types) > 1:
        _logger.warning(
            "Several time off types deducted extra hours: banked overtime goes to "
            "the allocations of work entry type %s only",
            type_id,
        )
    # the 19.0 balance (_get_deductible_employee_overtime) is made of overtime lines,
    # deductible allocations and deductible leaves, so an employee who owes hours
    # through the last two alone (no approved line) has a balance too
    cr.execute(
        """
        WITH employees AS (
            SELECT line.employee_id FROM hr_attendance_overtime_line line
            WHERE line.compensable_as_leave AND line.status = 'approved'
            UNION
            SELECT alloc.employee_id FROM hr_leave_allocation alloc
            JOIN hr_leave_type lt ON lt.id = alloc.holiday_status_id
            WHERE lt.overtime_deductible
                AND alloc.state IN ('confirm', 'validate', 'validate1')
            UNION
            SELECT leave.employee_id FROM hr_leave leave
            JOIN hr_leave_type lt ON lt.id = leave.holiday_status_id
            WHERE lt.overtime_deductible AND NOT lt.requires_allocation
                AND leave.state NOT IN ('refuse', 'cancel')
        )
        SELECT emp.employee_id,
            COALESCE((
                SELECT sum(line.manual_duration)
                FROM hr_attendance_overtime_line line
                WHERE line.employee_id = emp.employee_id
                    AND line.compensable_as_leave AND line.status = 'approved'
            ), 0)
            - COALESCE((
                SELECT sum(alloc.number_of_hours_display)
                FROM hr_leave_allocation alloc
                JOIN hr_leave_type lt ON lt.id = alloc.holiday_status_id
                WHERE alloc.employee_id = emp.employee_id AND lt.overtime_deductible
                    AND alloc.state IN ('confirm', 'validate', 'validate1')
            ), 0)
            - COALESCE((
                SELECT sum(leave.number_of_hours)
                FROM hr_leave leave
                JOIN hr_leave_type lt ON lt.id = leave.holiday_status_id
                WHERE leave.employee_id = emp.employee_id AND lt.overtime_deductible
                    AND NOT lt.requires_allocation AND lt.id != %(lt)s
                    AND leave.state NOT IN ('refuse', 'cancel')
            ), 0),
            LEAST(
                (
                    SELECT min(line.date) FROM hr_attendance_overtime_line line
                    WHERE line.employee_id = emp.employee_id
                        AND line.compensable_as_leave AND line.status = 'approved'
                ),
                (
                    SELECT min(alloc.date_from) FROM hr_leave_allocation alloc
                    JOIN hr_leave_type lt ON lt.id = alloc.holiday_status_id
                    WHERE alloc.employee_id = emp.employee_id AND lt.overtime_deductible
                        AND alloc.state IN ('confirm', 'validate', 'validate1')
                ),
                (
                    -- a leave counts from its UTC start too: for an employee east of
                    -- UTC that is the day before its local request date, and 20.0
                    -- skips an allocation that starts after the UTC end of the leave
                    SELECT min(LEAST(leave.request_date_from, leave.date_from::date))
                    FROM hr_leave leave
                    JOIN hr_leave_type lt ON lt.id = leave.holiday_status_id
                    WHERE leave.employee_id = emp.employee_id
                        AND (lt.id = %(lt)s OR (
                            lt.overtime_deductible AND NOT lt.requires_allocation))
                        AND leave.state NOT IN ('refuse', 'cancel')
                )
            )
        FROM employees emp
        WHERE emp.employee_id IS NOT NULL
        """,
        {"lt": leave_type_id},
    )
    balances = cr.fetchall()
    if not requires_allocation:
        openupgrade.logged_query(
            cr,
            "UPDATE hr_work_entry_type SET requires_allocation = TRUE WHERE id = %s",
            (type_id,),
        )
    # time_rule_deduction: a balance may be negative, as time rules make them
    allocations = (
        env["hr.leave.allocation"]
        .with_context(
            tracking_disable=True, mail_notrack=True, time_rule_deduction=True
        )
        .create(
            [
                {
                    "name": env._("Extra hours banked in 19.0"),
                    "employee_id": employee_id,
                    "work_entry_type_id": type_id,
                    "number_of_hours": hours,
                    # no date at all (a leave without request date, set by SQL or
                    # RPC) leaves the required date_from to its default, today
                    **({"date_from": date_from} if date_from else {}),
                }
                for employee_id, hours, date_from in balances
            ]
        )
    )
    allocations._action_validate()
    _log_attendance_credits(env, allocations)
    openupgrade.logged_query(
        cr,
        """
        UPDATE hr_time_rule rule
        SET leave_compensation_rate = 1.0, allocation_type_id = %s
        FROM ir_model_data new_imd, ir_model_data old_imd,
            hr_attendance_overtime_rule old
        WHERE new_imd.module = 'hr_work_entry'
            AND new_imd.name = 'hr_time_rule_employee_schedule'
            AND new_imd.model = 'hr.time.rule' AND rule.id = new_imd.res_id
            AND old_imd.module = 'hr_attendance'
            AND old_imd.name = 'hr_attendance_overtime_employee_schedule_rule'
            AND old_imd.model = 'hr.attendance.overtime.rule'
            AND old.id = old_imd.res_id AND old.compensable_as_leave
        """,
        (type_id,),
    )
    cr.execute(
        """
        SELECT count(*) FROM hr_attendance_overtime_rule rule
        WHERE rule.compensable_as_leave AND rule.id NOT IN (
            SELECT res_id FROM ir_model_data
            WHERE module = 'hr_attendance'
                AND name = 'hr_attendance_overtime_employee_schedule_rule')
        """
    )
    (count,) = cr.fetchone()
    if count:
        _logger.warning(
            "%s other overtime rules gave extra hours back as time off: set the rate "
            "and type to allocate on the equivalent time rules",
            count,
        )


def _log_attendance_credits(env, allocations):
    """Log the overtime of each attendance (an overtime line starts at its check in)
    on the allocation, in days of the allocation"""
    allocation_by_employee = {alloc.employee_id.id: alloc for alloc in allocations}
    if not allocation_by_employee:
        return
    env.cr.execute(
        """
        SELECT line.employee_id, line.attendance_id, sum(line.manual_duration)
        FROM (
            -- attendances may share a check in (an open one does not overlap):
            -- credit each line to one of them, the closed one that made it
            SELECT DISTINCT ON (line.id) line.id, line.employee_id,
                line.manual_duration, att.id AS attendance_id
            FROM hr_attendance_overtime_line line
            JOIN hr_attendance att ON att.employee_id = line.employee_id
                AND att.check_in = line.time_start
            WHERE line.compensable_as_leave AND line.status = 'approved'
                AND line.employee_id IN %s
            ORDER BY line.id, att.check_out IS NULL, att.id
        ) line
        GROUP BY line.employee_id, line.attendance_id
        """,
        (tuple(allocation_by_employee),),
    )
    vals = []
    for employee_id, attendance_id, hours in env.cr.fetchall():
        allocation = allocation_by_employee[employee_id]
        hours_per_day = allocation._get_employee_hours_per_day()
        if hours and hours_per_day:
            vals.append(
                {
                    "res_model": "hr.attendance",
                    "res_id": attendance_id,
                    "allocation_id": allocation.id,
                    "days": hours / hours_per_day,
                }
            )
    env["hr.time.rule.allocation.log"].sudo().create(vals)


@openupgrade.migrate()
def migrate(env, version):
    overtime_compensation(env)
