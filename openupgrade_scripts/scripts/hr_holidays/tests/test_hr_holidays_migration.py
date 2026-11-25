# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import date

from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test

LEAVE_TYPE_ID = "openupgrade_legacy_20_0_leave_type_id"


@openupgrade_test
class TestHrHolidaysMigration(TransactionCase):
    def _type(self, name):
        return self.env["hr.work.entry.type"].search([("name", "=", name)])

    def test_leave_type_references(self):
        """Test that every time off, allocation and plan keeps its type"""
        for table, old in (
            ("hr_leave", "holiday_status_id"),
            ("hr_leave_allocation", "holiday_status_id"),
            ("hr_leave_accrual_plan", "time_off_type_id"),
        ):
            self.env.cr.execute(
                f"""
                SELECT count(*), count(*) FILTER (
                    WHERE we."{LEAVE_TYPE_ID}" IS DISTINCT FROM t.{old})
                FROM {table} t
                LEFT JOIN hr_work_entry_type we ON we.id = t.work_entry_type_id
                WHERE t.{old} IS NOT NULL
                """
            )
            total, wrong = self.env.cr.fetchone()
            self.assertTrue(total, table)
            self.assertEqual(wrong, 0, table)

    def test_merged_types(self):
        """Test that a leave type takes over its work entry type, or gets its own"""
        sick = self.env.ref("hr_holidays.leave_type_sick_time_off")
        self.assertEqual(sick._name, "hr.work.entry.type")
        self.assertEqual(
            sick, self.env.ref("hr_work_entry.generic_work_entry_type_sick_leave")
        )
        self.assertEqual(sick.name, "Sick Time Off")
        self.assertEqual(sick.count_as, "absence")
        sick_be = self.env.ref(
            "hr_holidays.l10n_be_leave_type_sick_leave_without_certificate"
        )
        self.assertNotEqual(sick_be, sick)
        self.assertEqual(sick_be.country_id, self.env.ref("base.be"))
        self.env.cr.execute(
            f'SELECT "{LEAVE_TYPE_ID}" FROM hr_work_entry_type WHERE id = %s',
            (sick_be.id,),
        )
        self.assertTrue(sick_be.code.endswith(f"_{self.env.cr.fetchone()[0]}"))
        hours = self._type("OU HL Hours")
        self.assertRecordValues(
            hours,
            [
                {
                    "requires_allocation": False,
                    "request_unit": "hour",
                    "unit_of_measure": "hour",
                    "leave_validation_type": "manager",
                    "count_as": "working_time",
                    "time_off_selectable": True,
                }
            ],
        )
        self.assertEqual(self._type("OU HL Half").unit_of_measure, "day")
        attendance = self.env.ref("hr_work_entry.generic_work_entry_type_attendance")
        self.assertFalse(attendance.time_off_selectable)

    def test_merged_types_selectable(self):
        """Test that a type whose count_as the merge changes is not selectable in
        working schedules as an absence, and that other types keep their value"""
        changed = self.env["hr.work.entry.type"].search(
            [
                ("code", "in", ("AESICKLEAVE50", "AESICKLEAVE0")),
                ("count_as", "=", "absence"),
            ]
        )
        self.assertFalse(any(changed.mapped("resource_calendar_selectable")))
        credit = self.env.ref(
            "hr_work_entry.l10n_be_work_entry_type_credit_time", False
        )
        if credit:
            self.assertEqual(credit.count_as, "absence")
            self.assertTrue(credit.resource_calendar_selectable)

    def test_cloned_types(self):
        """Test that a leave type sharing a work entry type gets a copy of it, with
        its external code"""
        first, second = self._type("OU HL Sick A"), self._type("OU HL Sick B")
        if not first:
            self.skipTest("no work entry types in 19.0")
        self.assertNotEqual(second, first)
        self.assertIn("OUHLSICK_", first.code + second.code)
        self.assertEqual(
            (first + second).mapped("external_code"), ["VENDOR_SICK", "VENDOR_SICK"]
        )

    def test_archived_duplicate_code(self):
        """Test that an archived type and its active replacement keep their code"""
        types = (
            self.env["hr.work.entry.type"]
            .with_context(active_test=False)
            .search([("code", "=", "OUHLDUP")])
        )
        if not types:
            self.skipTest("no work entry types in 19.0")
        self.assertEqual(sorted(types.mapped("active")), [False, True])

    def test_request_duration(self):
        """Test the duration of time off requested in hours and half days"""
        leaves = self.env["hr.leave"].search([("name", "=like", "OU HL %")])
        self.assertEqual(
            {leave.name: leave.request_duration for leave in leaves},
            {
                "OU HL hours": "specific",
                "OU HL afternoon": "pm",
                "OU HL two days": "full",
            },
        )
        hours = leaves.filtered(lambda leave: leave.name == "OU HL hours")
        self.assertEqual((hours.request_hour_from, hours.request_hour_to), (9.0, 11.0))

    def test_accrual(self):
        """Test that the accrual goes on from the last 19.0 accrual, once"""
        allocation = self.env["hr.leave.allocation"].search(
            [("accrual_plan_id.name", "=", "OU HL Plan")]
        )
        self.assertEqual(len(allocation), 1)
        self.assertEqual(allocation.number_of_days, 10)
        self.assertTrue(allocation.last_accrual)
        self.assertEqual(
            allocation.accrual_plan_id.level_ids.max_carriedover_duration, 5
        )
        self.env[
            "hr.leave.allocation"
        ]._get_to_update_accrual_allocations()._update_accrual()
        self.assertEqual(allocation.number_of_days, 10)
        # the day of November is accrued on the next call
        allocation._update_accrual(date(2026, 12, 1))
        self.assertEqual(allocation.number_of_days, 11)

    def test_employee_group(self):
        """Test that internal users keep their time off, and their default type"""
        user = self.env["res.users"].search([("login", "=", "ou_hl_user")])
        self.assertIn(
            self.env.ref("hr_holidays.group_hr_holidays_employee"), user.all_group_ids
        )
        leaves = self.env["hr.leave"].with_user(user).search([])
        self.assertEqual(len(leaves), 3)
        self.assertEqual(
            self.env["ir.default"]._get(
                "hr.leave", "work_entry_type_id", user_id=user.id
            ),
            self._type("OU HL Hours").id,
        )
