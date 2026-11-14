from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestAnalyticMigration(TransactionCase):
    def test_distribution_model_required(self):
        """Models without a distribution got an empty one and the column is NOT NULL"""
        self.env.cr.execute(
            """
            SELECT is_nullable FROM information_schema.columns
            WHERE table_name = 'account_analytic_distribution_model'
            AND column_name = 'analytic_distribution'
            """
        )
        self.assertEqual(self.env.cr.fetchone()[0], "NO")
        self.env.cr.execute(
            "SELECT count(*) FROM account_analytic_distribution_model "
            "WHERE analytic_distribution = '{}'::jsonb"
        )
        self.assertGreaterEqual(self.env.cr.fetchone()[0], 1)
        self.assertEqual(
            self.env["account.analytic.distribution.model"]._get_distribution({}), {}
        )

    def test_project_plan_name(self):
        """The project plan on its v19 name is renamed, complete names follow"""
        plan = self.env.ref("analytic.analytic_plan_projects").with_context(
            lang="en_US"
        )
        self.assertEqual(plan.name, "Project Plan")
        self.assertEqual(plan.complete_name, "Project Plan")
        sub_plan = self.env["account.analytic.plan"].search(
            [("name", "=", "OU v19 sub-plan")]
        )
        self.assertEqual(sub_plan.complete_name, "Project Plan / OU v19 sub-plan")
