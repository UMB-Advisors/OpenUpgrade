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

    def test_time_rule(self):
        """Test that the default time rule credits overtime to the overtime type"""
        rule = self.env.ref("hr_work_entry.hr_time_rule_employee_schedule")
        self.assertEqual(rule.leave_compensation_rate, 1.0)
        self.assertEqual(
            rule.allocation_type_id,
            self.env.ref("hr_holidays.holiday_status_extra_hours"),
        )
