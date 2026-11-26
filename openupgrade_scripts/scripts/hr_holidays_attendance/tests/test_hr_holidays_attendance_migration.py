# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestHrHolidaysAttendanceMigration(TransactionCase):
    def test_banked_overtime(self):
        """Test that the 19.0 overtime balance is an allocation of the overtime type"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Employee")])
        extra_hours = self.env.ref("hr_holidays.holiday_status_extra_hours")
        self.assertEqual(extra_hours._name, "hr.work.entry.type")
        self.assertTrue(extra_hours.requires_allocation)
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertRecordValues(
            allocation,
            [{"work_entry_type_id": extra_hours.id, "state": "validate"}],
        )
        self.assertAlmostEqual(allocation.number_of_hours, 2.0)
        data = extra_hours.get_allocation_data(employee)[employee]
        remaining = [info["virtual_remaining_leaves"] for _n, info, *_r in data]
        self.assertEqual(remaining, [1.0])

    def test_negative_balance(self):
        """Test that hours owed in 19.0 are a negative allocation, which time rules
        credit next"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Debtor")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertRecordValues(
            allocation,
            [
                {
                    "work_entry_type_id": self.env.ref(
                        "hr_holidays.holiday_status_extra_hours"
                    ).id,
                    "state": "validate",
                    "date_to": False,
                }
            ],
        )
        self.assertAlmostEqual(allocation.number_of_hours, -2.0)

    def test_attendance_credit(self):
        """Test that deleting an attendance takes back what it banked, once"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Employee")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.env["hr.attendance"].search([("employee_id", "=", employee.id)]).unlink()
        self.assertAlmostEqual(allocation.number_of_hours, 0.0)

    def test_zero_balance(self):
        """Test that a balance of zero is kept as an allocation, to reverse against"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Zero")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertRecordValues(
            allocation,
            [
                {
                    "work_entry_type_id": self.env.ref(
                        "hr_holidays.holiday_status_extra_hours"
                    ).id,
                    "state": "validate",
                    "date_to": False,
                }
            ],
        )
        self.assertAlmostEqual(allocation.number_of_hours, 0.0)

    def test_debt_without_overtime_line(self):
        """Test that hours owed through leaves alone, with no approved overtime line,
        are kept as a negative allocation, not lost"""
        extra_hours = self.env.ref("hr_holidays.holiday_status_extra_hours")
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Owing Other")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertRecordValues(
            allocation,
            [
                {
                    "work_entry_type_id": extra_hours.id,
                    "state": "validate",
                    "date_to": False,
                }
            ],
        )
        self.assertAlmostEqual(allocation.number_of_hours, -1.0)

    def test_debt_of_overtime_type_leave(self):
        """Test that an employee whose only 19.0 trace is a leave of the overtime type
        has an allocation to take that leave from"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Owing Extra")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertEqual(len(allocation), 1)
        self.assertAlmostEqual(allocation.number_of_hours, 0.0)

    def test_leave_without_date(self):
        """Test that a debt whose only leave has no date still upgrades, from today"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA No Date")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        self.assertEqual(len(allocation), 1)
        self.assertAlmostEqual(allocation.number_of_hours, -1.0)
        self.assertTrue(allocation.date_from)

    def test_leave_east_of_utc(self):
        """Test that a leave starting the day before its request date in UTC (Tokyo,
        before 09:00) is taken from the allocation in full: 20.0 skips an allocation
        that starts after the UTC end of the leave, and consumes only what the
        allocation covers"""
        extra_hours = self.env.ref("hr_holidays.holiday_status_extra_hours")
        for name, taken in (
            ("OU HLA Tokyo Crossing", 2.0),
            ("OU HLA Tokyo Before", 1.5),
        ):
            employee = self.env["hr.employee"].search([("name", "=", name)])
            allocation = self.env["hr.leave.allocation"].search(
                [("employee_id", "=", employee.id)]
            )
            leave = self.env["hr.leave"].search([("employee_id", "=", employee.id)])
            self.assertEqual(leave.date_from.date().isoformat(), "2026-10-11", name)
            self.assertLessEqual(allocation.date_from, leave.date_to.date(), name)
            self.assertAlmostEqual(allocation.number_of_hours, 3.0)
            data = extra_hours.get_allocation_data(employee)[employee]
            remaining = [info["virtual_remaining_leaves"] for _n, info, *_r in data]
            self.assertEqual(remaining, [3.0 - taken], name)

    def test_attendances_with_one_check_in(self):
        """Test that overtime is logged once, on the closed attendance, when two
        attendances share the check in"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Twin")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        closed = self.env["hr.attendance"].search(
            [("employee_id", "=", employee.id), ("check_out", "!=", False)]
        )
        logs = self.env["hr.time.rule.allocation.log"].search(
            [("allocation_id", "=", allocation.id)]
        )
        self.assertEqual(len(logs), 1)
        self.assertEqual((logs.res_model, logs.res_id), ("hr.attendance", closed.id))
        self.assertAlmostEqual(
            logs.days, 2.0 / allocation._get_employee_hours_per_day()
        )

    def test_attendance_correction(self):
        """Test that correcting an attendance credits its new overtime in place of
        what it banked in 19.0, not on top of it"""
        employee = self.env["hr.employee"].search([("name", "=", "OU HLA Employee")])
        allocation = self.env["hr.leave.allocation"].search(
            [("employee_id", "=", employee.id)]
        )
        attendance = self.env["hr.attendance"].search(
            [("employee_id", "=", employee.id)]
        )
        hours_per_day = allocation._get_employee_hours_per_day()
        log_model = self.env["hr.time.rule.allocation.log"]
        # the 19.0 overtime of 2 hours is logged, in days of the allocation
        logs = log_model.search([("allocation_id", "=", allocation.id)])
        self.assertEqual(len(logs), 1)
        self.assertAlmostEqual(logs.days, 2.0 / hours_per_day)
        # the default time rule credits attendances of the generic type
        attendance.with_context(skip_time_rules=True).write(
            {
                "work_entry_type_id": self.env.ref(
                    "hr_work_entry.generic_work_entry_type_attendance"
                ).id
            }
        )
        attendance.write({"check_out": "2026-10-05 19:00:00"})
        # 7:00 to 19:00 is 3 extra hours: the 2 banked are taken back, not kept
        logs = log_model.search([("allocation_id", "=", allocation.id)])
        self.assertEqual(len(logs), 1)
        self.assertAlmostEqual(logs.days, 3.0 / hours_per_day)
        self.assertAlmostEqual(allocation.number_of_days, 3.0 / hours_per_day)
        self.assertAlmostEqual(allocation.number_of_hours, 3.0)

    def test_time_rule(self):
        """Test that the default time rule credits overtime to the overtime type"""
        rule = self.env.ref("hr_work_entry.hr_time_rule_employee_schedule")
        self.assertEqual(rule.leave_compensation_rate, 1.0)
        self.assertEqual(
            rule.allocation_type_id,
            self.env.ref("hr_holidays.holiday_status_extra_hours"),
        )
