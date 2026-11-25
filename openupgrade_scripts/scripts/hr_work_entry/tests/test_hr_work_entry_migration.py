# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestHrWorkEntryMigration(TransactionCase):
    def test_count_as(self):
        """Test that types of time off count as absence"""
        types = self.env["hr.work.entry.type"].search([("code", "like", "OUWE")])
        self.assertEqual(
            {t.code: t.count_as for t in types},
            {"OUWEABS": "absence", "OUWEWORK": "working_time"},
        )

    def test_generic_types(self):
        """Test that the 19.0 generic types are the generic types of 20.0"""
        home = self.env.ref("hr_work_entry.generic_work_entry_type_home_working")
        calendar = self.env["resource.calendar"].search(
            [("name", "=", "OU WE Calendar")]
        )
        afternoons = calendar.attendance_ids.filtered(
            lambda a: a.day_period == "afternoon"
        )
        self.assertTrue(afternoons)
        self.assertEqual(afternoons.work_entry_type_id, home)
        self.assertEqual(home.code, "002.08")
        leave = self.env.ref("hr_work_entry.generic_work_entry_type_leave")
        self.assertEqual(leave.count_as, "absence")
        self.assertEqual(
            self.env["hr.work.entry.type"].search_count(
                [("code", "=", "LEAVE100"), ("country_id", "=", False)]
            ),
            1,
        )
        self.assertEqual(
            self.env.ref("hr_work_entry.l10n_au_work_entry_type_overtime_regular").code,
            "AU.OT",
        )

    def test_work_entries(self):
        """Test that work entries are kept and do not block deleting the employee"""
        employee = self.env["hr.employee"].search([("name", "=", "OU WE Employee")])
        self.env.cr.execute(
            "SELECT count(*) FROM openupgrade_legacy_20_0_hr_work_entry "
            "WHERE employee_id = %s",
            (employee.id,),
        )
        self.assertEqual(self.env.cr.fetchone()[0], 2)
        employee.unlink()
        self.env.flush_all()
        self.assertFalse(
            self.env.ref("hr_work_entry.ir_cron_generate_missing_work_entries", False)
        )
