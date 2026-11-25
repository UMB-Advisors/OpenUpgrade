from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestSurveyMigration(TransactionCase):
    def test_certification_report_layout(self):
        """v19 colored layouts map to the v20 company-colored ones"""
        surveys = self.env["survey.survey"].search([("title", "=like", "OU survey %")])
        self.assertEqual(
            {s.title: s.certification_report_layout for s in surveys},
            {
                "OU survey modern_purple": "modern_company",
                "OU survey modern_blue": "modern_company",
                "OU survey modern_gold": "modern_company",
                "OU survey classic_purple": "classic-1_company",
                "OU survey classic_blue": "classic-1_company",
                "OU survey classic_gold": "classic-1_company",
            },
        )
        self.assertFalse(
            self.env["survey.survey"].search_count(
                [("certification_report_layout", "=", False)]
            )
        )

    def test_digest_kpis(self):
        """the default digest gets the new survey KPIs, as on a new database"""
        digest = self.env.ref("digest.digest_digest_default")
        self.assertTrue(digest.kpi_nbr_of_answers)
        self.assertTrue(digest.kpi_nbr_of_certified_participants)
