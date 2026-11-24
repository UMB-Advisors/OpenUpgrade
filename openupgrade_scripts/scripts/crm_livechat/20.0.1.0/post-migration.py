# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _forward_steps(env):
    """Add a 'Forward to Operator' step right after each former 'Create Lead &
    Forward' step, shown on the same answers and with the same expertise. v20
    forwards to any available operator: v19 picked an operator of the lead's
    sales team and assigned the lead to them. The next step of a step is the
    first one with a strictly greater sequence (_fetch_next_step), so the new
    step takes the next sequence and the steps after it move one down"""
    legacy = openupgrade.get_legacy_name("step_type")
    env.cr.execute(
        f"""
        SELECT id, chatbot_script_id, sequence FROM chatbot_script_step
        WHERE {legacy} = 'create_lead_and_forward'
        ORDER BY chatbot_script_id, sequence DESC, id DESC
        """
    )
    for step_id, script_id, sequence in env.cr.fetchall():
        # make room: the steps after this one move one place down
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE chatbot_script_step SET sequence = sequence + 1
            WHERE chatbot_script_id = %(script)s AND sequence > %(sequence)s
            """,
            {"script": script_id, "sequence": sequence},
        )
        env.invalidate_all()
        step = env["chatbot.script.step"].browse(step_id)
        env["chatbot.script.step"].create(
            {
                "chatbot_script_id": script_id,
                "sequence": sequence + 1,
                "step_type": "forward_operator",
                "triggering_answer_ids": [(6, 0, step.triggering_answer_ids.ids)],
                "operator_expertise_ids": [(6, 0, step.operator_expertise_ids.ids)],
            }
        )


@openupgrade.migrate()
def migrate(env, version):
    _forward_steps(env)
