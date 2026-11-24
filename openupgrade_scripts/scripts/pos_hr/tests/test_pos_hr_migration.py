from collections import defaultdict

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test

# 19.0 role -> 20.0 role
ROLES = {"manager": "manager", "cashier": "cashier", "minimal": "restrictive"}


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPosHrMigration(TransactionCase):
    def test_login_and_roles(self):
        """the employees who could log in to a register still can, with the
        20.0 equivalent of their 19.0 role"""
        self.env.cr.execute("SELECT config_id, employee_id, role FROM ou_g3_pos_hr")
        expected = defaultdict(dict)
        for config_id, employee_id, role in self.env.cr.fetchall():
            expected[config_id][employee_id] = ROLES[role]
        self.assertEqual(len(expected), 2)
        for config_id, roles in expected.items():
            config = self.env["pos.config"].browse(config_id)
            allowed = self.env["hr.employee"].search(
                config._employee_domain(self.env.uid)
            )
            got = {
                row["id"]: row["_role"]
                for row in allowed._load_pos_data_read(allowed, config)
            }
            self.assertEqual(got, roles, config.name)

    def test_exclusive_lists(self):
        """20.0 expects one list per employee"""
        for config in self.env["pos.config"].search([]):
            lists = [
                config.supervised_employee_ids,
                config.restrictive_employee_ids,
                config.cashier_employee_ids,
                config.manager_employee_ids,
            ]
            for i, first in enumerate(lists):
                for second in lists[i + 1 :]:
                    self.assertFalse(first & second, config.name)

    def test_session_seller(self):
        """the employee of the user who opened a session still open keeps the
        19.0 cashier role"""
        self.env.cr.execute(
            "SELECT config_id, employee_id, role FROM ou_g3_pos_hr_session"
        )
        config_id, employee_id, role = self.env.cr.fetchone()
        self.assertEqual(role, "cashier")
        config = self.env["pos.config"].browse(config_id)
        allowed = self.env["hr.employee"].search(
            config._employee_domain(config.current_user_id.id)
        )
        roles = {
            row["id"]: row["_role"]
            for row in allowed._load_pos_data_read(allowed, config)
        }
        self.assertEqual(roles.get(employee_id), ROLES[role])

    def test_rescue_session_user(self):
        """the user of a rescue session was not the session's user in 19.0:
        their employee gets no role"""
        self.env.cr.execute("SELECT config_id, employee_id FROM ou_g3_pos_hr_rescue")
        config_id, employee_id = self.env.cr.fetchone()
        config = self.env["pos.config"].browse(config_id)
        listed = (
            config.supervised_employee_ids
            | config.restrictive_employee_ids
            | config.cashier_employee_ids
            | config.manager_employee_ids
        )
        self.assertNotIn(employee_id, listed.ids)
