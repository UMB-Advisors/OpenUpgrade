# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
env = locals().get("env")

WorkEntryType = env["hr.work.entry.type"]
WorkEntryType.create({"name": "OU WE Absence", "code": "OUWEABS", "is_leave": True})
WorkEntryType.create({"name": "OU WE Work", "code": "OUWEWORK", "is_leave": False})

# a schedule whose afternoons are worked from home, a generic 19.0 type
calendar = env["resource.calendar"].create({"name": "OU WE Calendar"})
calendar.attendance_ids.filtered(lambda a: a.day_period == "afternoon").write(
    {"work_entry_type_id": env.ref("hr_work_entry.work_entry_type_home_working").id}
)

# an employee with work entries, which 20.0 community does not model anymore
employee = env["hr.employee"].create(
    {"name": "OU WE Employee", "resource_calendar_id": calendar.id}
)
env["hr.work.entry"].create(
    [
        {
            "name": f"OU WE {day}",
            "employee_id": employee.id,
            "version_id": employee.version_id.id,
            "work_entry_type_id": env.ref(
                "hr_work_entry.work_entry_type_attendance"
            ).id,
            "date": f"2026-10-{day:02d}",
            "duration": 8,
        }
        for day in (5, 6)
    ]
)
env.cr.commit()
