from datetime import date

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestHrMaintenanceMigration(TransactionCase):
    def _equipment(self, name):
        return self.env["maintenance.equipment"].search(
            [("name", "=", f"OU v19 {name} equipment")]
        )

    def test_assign_to(self):
        """equipment keeps who it is used by while the field moves to maintenance"""
        user = self.env["res.users"].search([("login", "=", "ou_v19_employee")])
        equipment = self._equipment("employee")
        self.assertEqual(equipment.equipment_assign_to, "employee")
        self.assertEqual(equipment.employee_id.name, "OU v19 employee")
        self.assertEqual(equipment.owner_user_id, user)
        equipment = self._equipment("department")
        self.assertEqual(equipment.equipment_assign_to, "department")
        self.assertEqual(equipment.department_id.name, "OU v19 department")
        self.assertEqual(equipment.owner_user_id, user)
        self.assertEqual(self._equipment("other").equipment_assign_to, "other")

    def test_assign_date(self):
        """equipment keeps the date it was assigned"""
        for name, assign_date in [
            ("employee", date(2021, 3, 4)),
            ("department", date(2022, 5, 6)),
            ("other", date(2023, 7, 8)),
        ]:
            self.assertEqual(self._equipment(name).assign_date, assign_date, name)
