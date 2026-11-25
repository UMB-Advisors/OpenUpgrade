import json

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
            steps.mapped("step_type"),
            ["question_selection", "create_lead", "forward_operator"],
        )
        self.assertEqual(steps[1]._fetch_next_step(steps.answer_ids), steps[2])

    def _walk(self, script, operator_found):
        """The labels of every path the bot takes in a script, as the data snippet
        records them for 19.0"""
        Answer = self.env["chatbot.script.answer"]
        paths = []

        def label(step):
            if step.step_type == "forward_operator":
                return "FWD"
            if step.step_type == "create_lead":
                return f"LEAD:{step.message}"
            return str(step.message)

        def go(step, selected, path):
            if step.step_type == "question_selection":
                for answer in step.answer_ids:
                    follow(step, selected | answer, path)
            else:
                follow(step, selected, path)

        def follow(step, selected, path):
            nxt = step._fetch_next_step(selected)
            if not nxt:
                paths.append(path)
                return
            path = [*path, label(nxt)]
            if operator_found and nxt.step_type == "forward_operator":
                paths.append(path)
                return
            go(nxt, selected, path)

        welcome = script._get_welcome_steps()
        go(welcome[-1], Answer, [label(step) for step in welcome])
        return len(welcome), sorted(paths)

    def test_the_bot_takes_the_paths_of_19(self):
        """Test that walking _fetch_next_step gives, for each answer, the path of
        19.0 with a forward step after each lead step it ran: tied steps, the welcome
        steps and questions not asked included"""
        self.env.cr.execute(
            "SELECT value FROM ir_config_parameter WHERE key = %s",
            ("ou_crm_livechat.walks",),
        )
        walks = json.loads(self.env.cr.fetchone()[0])
        self.assertGreaterEqual(len(walks), 10)
        for title, old in walks.items():
            script = self.env["chatbot.script"].search([("title", "=", title)])
            welcome_length = old["welcome"]
            for mode, found in (("found", True), ("carried_on", False)):
                expected = []
                for path in old[mode]:
                    new = path[:welcome_length]
                    for step in path[welcome_length:]:
                        new += [step, "FWD"] if step.startswith("LEAD:") else [step]
                    expected.append(new)
                length, paths = self._walk(script, found)
                self.assertEqual(length, welcome_length, title)
                self.assertEqual(paths, sorted(expected), f"{title} {mode}")

    def test_lead_steps_that_never_ran_get_no_forward(self):
        """Test that a lead step skipped after an earlier sibling, or only posted as
        a welcome step, is not followed by a forward step"""
        for title in (
            "OU walk tie shadowed",
            "OU walk tie open",
            "OU walk welcome",
        ):
            script = self.env["chatbot.script"].search([("title", "=", title)])
            self.assertFalse(
                script.script_step_ids.filtered(
                    lambda s: s.step_type == "forward_operator"
                ),
                title,
            )

    def test_forward_steps_follow_where_the_lead_step_ran(self):
        """Test the forward steps of a lead step that ties an earlier sibling: one on
        the answers the sibling does not trigger on, or one per way the sibling is
        not triggered"""
        partial = self.env["chatbot.script"].search(
            [("title", "=", "OU walk tie partial")]
        )
        forward = partial.script_step_ids.filtered(
            lambda s: s.step_type == "forward_operator"
        )
        self.assertEqual(forward.triggering_answer_ids.mapped("name"), ["Maybe"])
        branch = self.env["chatbot.script"].search([("title", "=", "OU walk branch")])
        forwards = branch.script_step_ids.filtered(
            lambda s: s.step_type == "forward_operator"
        )
        self.assertEqual(
            sorted(
                forwards.mapped(
                    lambda s: sorted(s.triggering_answer_ids.mapped("name"))
                )
            ),
            [["B", "C"], ["Y"]],
        )
        self.assertEqual(len(set(forwards.mapped("sequence"))), 1)
