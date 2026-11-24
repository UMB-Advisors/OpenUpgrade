from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestHrFleetMigration(TransactionCase):
    def test_fleet_manager_responsible(self):
        template = self.env["mail.activity.plan.template"].search(
            [("summary", "=", "OU v19 fleet manager step")]
        )
        self.assertEqual(template.responsible_type, "on_demand")
        self.env.cr.execute(
            "SELECT COUNT(*) FROM mail_activity_plan_template "
            "WHERE responsible_type = 'fleet_manager'"
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_offboarding_template_deleted(self):
        self.assertFalse(
            self.env.ref("hr_fleet.offboarding_fleet", raise_if_not_found=False)
        )
