# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from openupgradelib import openupgrade

LEAVE_TYPE_ID = openupgrade.get_legacy_name("leave_type_id")

_leave_type_columns = [
    "create_calendar_meeting",
    "hide_on_dashboard",
    "leave_validation_type",
    "requires_allocation",
    "employee_requests",
    "allocation_validation_type",
    "request_unit",
    "unpaid",
    "include_public_holidays_in_duration",
    "leave_notif_subtype_id",
    "allocation_notif_subtype_id",
    "support_document",
    "allow_request_on_top",
    "elligible_for_accrual_rate",
    "allows_negative",
    "max_allowed_negative",
]


def hr_work_entry_type_time_off(env):
    """Copy the time off settings of the merged leave types. Only those are selectable
    in time off, as the leave types were in 19.0; 19.0 counted allocations in hours for
    types requested in hours, else in days."""
    assignments = ", ".join(f"{col} = lt.{col}" for col in _leave_type_columns)
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE hr_work_entry_type we
        SET {assignments},
            unit_of_measure = CASE WHEN lt.request_unit = 'hour' THEN 'hour'
                ELSE 'day' END
        FROM hr_leave_type lt
        WHERE lt.id = we."{LEAVE_TYPE_ID}"
        """,
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE hr_work_entry_type
        SET time_off_selectable = "{LEAVE_TYPE_ID}" IS NOT NULL
        """,
    )


def ir_default_leave_type(env):
    """Defaults of the many2one to hr.leave.type move to work_entry_type_id."""
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE ir_default d SET field_id = new.id, json_value = we.id::text
        FROM ir_model_fields old, ir_model_fields new, hr_work_entry_type we
        WHERE old.id = d.field_id AND old.relation = 'hr.leave.type'
            AND new.model = old.model AND new.name = 'work_entry_type_id'
            AND d.json_value ~ '^[0-9]+$' AND we."{LEAVE_TYPE_ID}" = d.json_value::int
        """,
    )


def hr_holidays_employee_group(env):
    """In 19.0 every internal user had their own time off and allocations; 20.0 gives
    those rules to the new group Time Off / Employee."""
    group = env.ref("hr_holidays.group_hr_holidays_employee")
    users = env.ref("base.group_user").with_context(active_test=False).all_user_ids
    group.user_ids |= users - group.all_user_ids


@openupgrade.migrate()
def migrate(env, version):
    hr_work_entry_type_time_off(env)
    ir_default_leave_type(env)
    hr_holidays_employee_group(env)
    openupgrade.load_data(env, "hr_holidays", "20.0.1.6/noupdate_changes_work.xml")
