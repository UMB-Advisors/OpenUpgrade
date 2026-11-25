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

# a zero balance: approved compensable overtime of 0 hours
zero = env["hr.employee"].create({"name": "OU HLA Zero", "tz": "UTC"})
zero.version_id.write(
    {
        "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
        "date_version": "2026-09-01",
    }
)
env["hr.attendance"].create(
    {
        "employee_id": zero.id,
        "check_in": "2026-10-05 07:00:00",
        "check_out": "2026-10-05 18:00:00",
    }
)
lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", zero.id)])
lines.write({"compensable_as_leave": True, "status": "approved", "manual_duration": 0})
balance = zero._get_deductible_employee_overtime()[zero]
assert balance == 0.0, balance

# employees owing 1 hour with no approved overtime line: the leave was taken against
# 1 extra hour, whose line was refused afterwards. The first leaves a type that is
# not the overtime type, the second one of the overtime type itself.
other_type = env["hr.leave.type"].create(
    {
        "name": "OU HLA other deductible",
        "requires_allocation": False,
        "overtime_deductible": True,
        "request_unit": "hour",
        "sequence": 999,
    }
)
for name, leave_type in (
    ("OU HLA Owing Other", other_type),
    ("OU HLA Owing Extra", extra_hours),
):
    owing = env["hr.employee"].create({"name": name, "tz": "UTC"})
    owing.version_id.write(
        {
            "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
            "date_version": "2026-09-01",
        }
    )
    env["hr.attendance"].create(
        {
            "employee_id": owing.id,
            "check_in": "2026-10-05 07:00:00",
            "check_out": "2026-10-05 18:00:00",
        }
    )
    lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", owing.id)])
    lines.write(
        {"compensable_as_leave": True, "status": "approved", "manual_duration": 0}
    )
    lines[:1].write({"manual_duration": 1.0})
    env["hr.leave"].with_context(leave_skip_state_check=True).create(
        {
            "name": "OU HLA owed leave",
            "employee_id": owing.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": "2026-10-12",
            "request_date_to": "2026-10-12",
            "request_hour_from": 9.0,
            "request_hour_to": 10.0,
        }
    )
    lines.write({"status": "refused"})
    balance = owing._get_deductible_employee_overtime()[owing]
    assert balance == -1.0, balance

# an employee owing 1 hour whose leave has no request date (set by SQL or RPC): no date
# to start its allocation from
nodate = env["hr.employee"].create({"name": "OU HLA No Date", "tz": "UTC"})
nodate.version_id.write(
    {
        "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
        "date_version": "2026-09-01",
    }
)
env["hr.attendance"].create(
    {
        "employee_id": nodate.id,
        "check_in": "2026-10-05 07:00:00",
        "check_out": "2026-10-05 18:00:00",
    }
)
lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", nodate.id)])
lines.write({"compensable_as_leave": True, "status": "approved", "manual_duration": 0})
lines[:1].write({"manual_duration": 1.0})
leave = (
    env["hr.leave"]
    .with_context(leave_skip_state_check=True)
    .create(
        {
            "name": "OU HLA undated leave",
            "employee_id": nodate.id,
            "holiday_status_id": other_type.id,
            "request_date_from": "2026-10-12",
            "request_date_to": "2026-10-12",
            "request_hour_from": 9.0,
            "request_hour_to": 10.0,
        }
    )
)
lines.write({"status": "refused"})
env.cr.execute(
    "UPDATE hr_leave SET request_date_from = NULL, date_from = NULL WHERE id = %s",
    (leave.id,),
)
leave.invalidate_recordset()
assert not leave.request_date_from and not leave.date_from, leave.date_from
assert leave.number_of_hours == 1.0, leave.number_of_hours
balance = nodate._get_deductible_employee_overtime()[nodate]
assert balance == -1.0, balance

# two attendances with one check in (the open one does not overlap the closed one), and
# 2 hours of approved overtime starting there
twin = env["hr.employee"].create({"name": "OU HLA Twin", "tz": "UTC"})
twin.version_id.write(
    {
        "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
        "date_version": "2026-09-01",
    }
)
env["hr.attendance"].create({"employee_id": twin.id, "check_in": "2026-10-12 08:00:00"})
env["hr.attendance"].create(
    {
        "employee_id": twin.id,
        "check_in": "2026-10-12 08:00:00",
        "check_out": "2026-10-12 19:00:00",
    }
)
lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", twin.id)])
lines.write({"compensable_as_leave": True, "status": "approved", "manual_duration": 0})
lines[:1].write({"manual_duration": 2.0})

# employees east of UTC, with 3 banked hours dated after the leave they
# took 2 hours (08:00-10:00, Tokyo) or 1.5 hours (07:00-08:30) from: the leave starts
# the day before its request date in UTC, so that is when the allocation must start
tokyo_calendar = env["resource.calendar"].create(
    {
        "name": "OU HLA Tokyo calendar",
        "tz": "Asia/Tokyo",
        "attendance_ids": [
            (
                0,
                0,
                {
                    "name": "Day",
                    "dayofweek": str(day),
                    "hour_from": 6.0,
                    "hour_to": 18.0,
                },
            )
            for day in range(7)
        ],
    }
)
for name, hour_from, hour_to, taken in (
    ("OU HLA Tokyo Crossing", 8.0, 10.0, 2.0),
    ("OU HLA Tokyo Before", 7.0, 8.5, 1.5),
):
    tokyo = env["hr.employee"].create({"name": name, "tz": "UTC"})
    tokyo.version_id.write(
        {
            "ruleset_id": env.ref("hr_attendance.hr_attendance_default_ruleset").id,
            "date_version": "2026-09-01",
        }
    )
    env["hr.attendance"].create(
        {
            "employee_id": tokyo.id,
            "check_in": "2026-10-05 07:00:00",
            "check_out": "2026-10-05 18:00:00",
        }
    )
    lines = env["hr.attendance.overtime.line"].search([("employee_id", "=", tokyo.id)])
    lines.write(
        {"compensable_as_leave": True, "status": "approved", "manual_duration": 0}
    )
    lines[:1].write({"manual_duration": 3.0})
    # the employee works in Tokyo from now on, so the leave is dated there
    tokyo.write({"tz": "Asia/Tokyo"})
    tokyo.version_id.write({"resource_calendar_id": tokyo_calendar.id})
    leave = (
        env["hr.leave"]
        .with_context(leave_skip_state_check=True)
        .create(
            {
                "name": "OU HLA Tokyo leave",
                "employee_id": tokyo.id,
                "holiday_status_id": extra_hours.id,
                "request_date_from": "2026-10-12",
                "request_date_to": "2026-10-12",
                "request_hour_from": hour_from,
                "request_hour_to": hour_to,
            }
        )
    )
    # the overtime is dated after the leave, which is the first date of the debt
    env.cr.execute(
        "UPDATE hr_attendance_overtime_line SET date = '2026-10-14' WHERE id IN %s",
        (tuple(lines.ids),),
    )
    assert leave.date_from.date().isoformat() == "2026-10-11", leave.date_from
    assert leave.number_of_hours == taken, leave.number_of_hours
    balance = tokyo._get_deductible_employee_overtime()[tokyo]
    assert balance == 3.0 - taken, balance
env.cr.commit()
