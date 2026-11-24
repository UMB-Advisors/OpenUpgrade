# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
env = locals().get("env")

# the default rule gives overtime back as time off; 2 extra hours approved, 1 taken
env.ref("hr_attendance.hr_attendance_overtime_employee_schedule_rule").write(
    {"compensable_as_leave": True}
)
employee = env["hr.employee"].create({"name": "OU HLA Employee", "tz": "UTC"})
employee.version_id.write(
    {
        "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
        "date_version": "2026-09-01",
    }
)
attendance = env["hr.attendance"].create(
    {
        "employee_id": employee.id,
        "check_in": "2026-10-05 07:00:00",
        "check_out": "2026-10-05 18:00:00",
    }
)
lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", employee.id)])
lines.write({"compensable_as_leave": True, "status": "approved", "manual_duration": 0})
lines[:1].write({"manual_duration": 2.0})
extra_hours = env.ref("hr_holidays.holiday_status_extra_hours")
assert extra_hours.overtime_deductible and not extra_hours.requires_allocation
env["hr.leave"].with_context(leave_skip_state_check=True).create(
    {
        "name": "OU HLA leave",
        "employee_id": employee.id,
        "holiday_status_id": extra_hours.id,
        "request_date_from": "2026-10-12",
        "request_date_to": "2026-10-12",
        "request_hour_from": 9.0,
        "request_hour_to": 10.0,
    }
)
balance = employee._get_deductible_employee_overtime()[employee]
assert balance == 1.0, balance

# an employee owing 2 hours: approved compensable overtime of -2 hours
debtor = env["hr.employee"].create({"name": "OU HLA Debtor", "tz": "UTC"})
debtor.version_id.write(
    {
        "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
        "date_version": "2026-09-01",
    }
)
env["hr.attendance"].create(
    {
        "employee_id": debtor.id,
        "check_in": "2026-10-05 07:00:00",
        "check_out": "2026-10-05 18:00:00",
    }
)
lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", debtor.id)])
lines.write({"compensable_as_leave": True, "status": "approved", "manual_duration": 0})
lines[:1].write({"manual_duration": -2.0})
balance = debtor._get_deductible_employee_overtime()[debtor]
assert balance == -2.0, balance
env.cr.commit()
