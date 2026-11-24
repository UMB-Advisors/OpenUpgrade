from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestCrmLivechatMigration(TransactionCase):
    def test_create_lead_and_forward(self):
        """the step creates the lead, a new step right after it forwards, on
        the same answer and with the same expertise"""
        script = self.env["chatbot.script"].search(
            [("title", "=", "OU lead and forward bot")]
        )
        steps = script.script_step_ids.sorted(lambda s: (s.sequence, s.id))
        self.assertEqual(
            steps.mapped("step_type"),
            ["text", "question_selection", "create_lead", "forward_operator", "text"],
        )
        lead_step, forward_step = steps[2], steps[3]
        yes = steps[1].answer_ids.filtered(lambda a: a.name == "Yes")
        self.assertEqual(lead_step.triggering_answer_ids, yes)
        self.assertEqual(forward_step.triggering_answer_ids, yes)
        self.assertEqual(
            forward_step.operator_expertise_ids.mapped("name"), ["OU sales expertise"]
        )
        self.assertEqual(
            lead_step.crm_team_id, self.env.ref("sales_team.team_sales_department")
        )
        self.assertIn("Creating your lead", str(lead_step.message))
        # the bot runs the steps in this order: the forward is not skipped
        self.assertEqual(lead_step._fetch_next_step(yes), forward_step)
        self.assertEqual(forward_step._fetch_next_step(yes), steps[4])
        self.assertFalse(
            self.env["chatbot.script.step"].search_count(
                [("step_type", "=", "create_lead_and_forward")]
            )
        )

    def test_create_lead_and_forward_last(self):
        """a script ending on the step now ends on a forward"""
        script = self.env["chatbot.script"].search(
            [("title", "=", "OU lead and forward last")]
        )
        steps = script.script_step_ids.sorted(lambda s: (s.sequence, s.id))
        self.assertEqual(
            steps.mapped("step_type"), ["text", "create_lead", "forward_operator"]
        )
        self.assertEqual(steps[1]._fetch_next_step(steps.answer_ids), steps[2])
