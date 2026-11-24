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
        # the default time rule credits attendances of the generic type
        attendance.with_context(skip_time_rules=True).write(
            {
                "work_entry_type_id": self.env.ref(
                    "hr_work_entry.generic_work_entry_type_attendance"
                ).id
            }
        )
        attendance.write({"check_out": "2026-10-05 19:00:00"})
        logs = self.env["hr.time.rule.allocation.log"].search(
            [("allocation_id", "=", allocation.id)]
        )
        self.assertTrue(logs)
        self.assertAlmostEqual(allocation.number_of_days, sum(logs.mapped("days")))

    def test_time_rule(self):
        """Test that the default time rule credits overtime to the overtime type"""
        rule = self.env.ref("hr_work_entry.hr_time_rule_employee_schedule")
        self.assertEqual(rule.leave_compensation_rate, 1.0)
        self.assertEqual(
            rule.allocation_type_id,
            self.env.ref("hr_holidays.holiday_status_extra_hours"),
        )
