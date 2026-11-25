# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
env = locals().get("env")

LeaveType = env["hr.leave.type"]
hours_type = LeaveType.create(
    {
        "name": "OU HL Hours",
        "request_unit": "hour",
        "requires_allocation": False,
        "leave_validation_type": "manager",
        "time_type": "other",
    }
)
half_type = LeaveType.create(
    {"name": "OU HL Half", "request_unit": "half_day", "requires_allocation": False}
)
user = env["res.users"].create(
    {
        "name": "OU HL User",
        "login": "ou_hl_user",
        "group_ids": [(6, 0, env.ref("base.group_user").ids)],
    }
)
employee = env["hr.employee"].create({"name": "OU HL Employee", "user_id": user.id})
env["ir.default"].set("hr.leave", "holiday_status_id", hours_type.id, user_id=user.id)

if "work_entry_type_id" in LeaveType._fields:
    WorkEntryType = env["hr.work.entry.type"]
    # two leave types on one work entry type exported to a third party
    vendor_sick = WorkEntryType.create(
        {
            "name": "OU HL Vendor Sick",
            "code": "OUHLSICK",
            "external_code": "VENDOR_SICK",
            "is_leave": True,
        }
    )
    for name in ("OU HL Sick A", "OU HL Sick B"):
        LeaveType.create(
            {
                "name": name,
                "requires_allocation": False,
                "work_entry_type_id": vendor_sick.id,
            }
        )
    # an archived type and the active type replacing it, with the same code
    WorkEntryType.create(
        {"name": "OU HL Old", "code": "OUHLDUP", "is_leave": True}
    ).active = False
    WorkEntryType.create({"name": "OU HL New", "code": "OUHLDUP", "is_leave": True})

Leave = env["hr.leave"].with_context(leave_skip_state_check=True)
for name, leave_type, values in (
    (
        "OU HL hours",
        hours_type,
        {"request_hour_from": 9.0, "request_hour_to": 11.0, "day": "2026-12-09"},
    ),
    (
        "OU HL afternoon",
        half_type,
        {
            "request_date_from_period": "pm",
            "request_date_to_period": "pm",
            "day": "2026-12-14",
        },
    ),
    ("OU HL two days", half_type, {"day": "2026-12-15", "to": "2026-12-16"}),
):
    leave = Leave.create(
        {
            "name": name,
            "employee_id": employee.id,
            "holiday_status_id": leave_type.id,
            "request_date_from": values["day"],
            "request_date_to": values.pop("to", values["day"]),
            **{k: v for k, v in values.items() if k != "day"},
        }
    )
    assert leave.request_unit_hours == (leave_type == hours_type), name
    assert leave.request_unit_half == (leave_type == half_type), name

# an accrual allocation run by the 19.0 cron, on a plan carrying over 5 days at most
plan = env["hr.leave.accrual.plan"].create(
    {
        "name": "OU HL Plan",
        "time_off_type_id": env.ref("hr_holidays.leave_type_paid_time_off").id,
        "level_ids": [
            (
                0,
                0,
                {
                    "added_value": 1,
                    "frequency": "monthly",
                    "action_with_unused_accruals": "all",
                    "carryover_options": "limited",
                    "postpone_max_days": 5,
                },
            )
        ],
    }
)
allocation = env["hr.leave.allocation"].create(
    {
        "name": "OU HL accrual",
        "employee_id": employee.id,
        "holiday_status_id": env.ref("hr_holidays.leave_type_paid_time_off").id,
        "allocation_type": "accrual",
        "accrual_plan_id": plan.id,
        "date_from": "2026-01-01",
        "number_of_days": 0,
    }
)
allocation.action_approve()
if allocation.state != "validate":
    allocation.action_approve()
assert allocation.state == "validate", allocation.state
env["hr.leave.allocation"]._update_accrual()
assert allocation.lastcall and allocation.nextcall > allocation.lastcall
# 19.0 starts accruing in the current period: the days of the past ones are entered
allocation.number_of_days = 10
env.flush_all()
assert allocation.number_of_days == 10, allocation.number_of_days
env.cr.commit()
