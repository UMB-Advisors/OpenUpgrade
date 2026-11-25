# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import itertools
import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)

# alternatives of a forward step to create for one lead step, at most
MAX_FORWARD_ALTERNATIVES = 16


def _triggers(step):
    """The triggering answers of a step, by the question step they belong to"""
    result = {}
    for answer in step.triggering_answer_ids:
        result.setdefault(answer.script_step_id.id, set()).add(answer.id)
    return result


def _tied_before(step, steps):
    """The steps with the sequence of this one and an earlier id: the bot skips a step
    after one of them (_fetch_next_step looks for a strictly greater sequence)"""
    return steps.filtered(lambda s: s.sequence == step.sequence and s.id < step.id)


def _unmatched(step, steps):
    """What makes the bot skip a step for its triggering answers, as the (question,
    answers) choices of which one holds: a question answered with an answer the step
    does not trigger on, or a question that was not asked (its own step is skipped),
    which is told from its own triggers in turn. None when that cannot be told: the
    question follows an earlier step of its sequence, which skips it too."""
    options = []
    for question_id, answers in _triggers(step).items():
        question = steps.browse(question_id)
        if _tied_before(question, steps):
            return None
        other = set(question.answer_ids.ids) - answers
        if other:
            options.append((question_id, other))
        if question.triggering_answer_ids:
            not_asked = _unmatched(question, steps)
            if not_asked is None:
                return None
            options += not_asked
    return options


def _forward_alternatives(lead, steps):
    """The trigger sets of the forward steps to add after a former 'Create Lead &
    Forward' step, so that the bot runs a forward step exactly when it ran that step
    in 19.0: an empty list when it never ran it. The next step of a step is, in both
    versions, the first step (by sequence, id) with a strictly greater sequence
    triggered by the answers selected (_fetch_next_step).

    - The welcome steps (up to the first that is not a text) are only posted, so the
      step was not run when it ends them.
    - A step with the sequence of an earlier one is skipped after it, and runs only
      when that sibling is not triggered. The new step has a greater sequence, so
      it would follow the sibling too: it triggers only where the sibling does not,
      which is one of several choices (see _unmatched), so one forward step per
      choice. They share a sequence, so at most one runs."""
    welcome_end = next((s for s in steps if s.step_type != "text"), steps[:0])
    if lead == welcome_end:
        return []
    lead_triggers = _triggers(lead)
    alternatives = [lead_triggers]
    inexact = []
    for sibling in _tied_before(lead, steps):
        options = _unmatched(sibling, steps)
        if options is None:
            inexact.append(sibling.id)
            continue
        alternatives = [
            {**alternative, question_id: answers}
            for alternative in alternatives
            for question_id, other in options
            if (answers := alternative.get(question_id, other) & other)
        ]
        if not alternatives:
            return []
    unique = {
        tuple(sorted((q, tuple(sorted(a))) for q, a in alternative.items()))
        for alternative in alternatives
    }
    if len(unique) > MAX_FORWARD_ALTERNATIVES:
        unique = {
            tuple(sorted((q, tuple(sorted(a))) for q, a in lead_triggers.items()))
        }
        inexact.append(-1)
    if inexact:
        _logger.warning(
            "Step %s of chatbot script %s shares its sequence with step(s) %s, whose "
            "triggers cannot be negated (-1: too many): the forward step added after "
            "it may also follow them",
            lead.id,
            lead.chatbot_script_id.id,
            inexact,
        )
    return [{q: set(a) for q, a in alternative} for alternative in sorted(unique)]


def _forward_steps(env):
    """Add a 'Forward to Operator' step right after each former 'Create Lead &
    Forward' step, shown on the same answers and with the same expertise. v20
    forwards to any available operator: v19 picked an operator of the lead's
    sales team and assigned the lead to them. The next step of a step is the
    first one with a strictly greater sequence (_fetch_next_step), so the new
    step takes the next sequence and the steps after it move one down. The new
    step must not run where the old one did not: see _forward_alternatives"""
    legacy = openupgrade.get_legacy_name("step_type")
    env.cr.execute(
        f"""
        SELECT id FROM chatbot_script_step
        WHERE {legacy} = 'create_lead_and_forward'
        """
    )
    lead_ids = [step_id for (step_id,) in env.cr.fetchall()]
    Step = env["chatbot.script.step"]
    plans = []
    for lead in Step.browse(lead_ids):
        steps = Step.search([("chatbot_script_id", "=", lead.chatbot_script_id.id)])
        plans.append(
            (
                lead.chatbot_script_id.id,
                lead.sequence,
                lead.id,
                _forward_alternatives(lead, steps),
                lead.operator_expertise_ids.ids,
            )
        )
    for script_id, sequence, _lead_id, alternatives, expertise_ids in sorted(
        plans, key=lambda plan: plan[:3], reverse=True
    ):
        if not alternatives:
            continue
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
        for triggers in alternatives:
            Step.create(
                {
                    "chatbot_script_id": script_id,
                    "sequence": sequence + 1,
                    "step_type": "forward_operator",
                    "triggering_answer_ids": [
                        (6, 0, list(itertools.chain.from_iterable(triggers.values())))
                    ],
                    "operator_expertise_ids": [(6, 0, expertise_ids)],
                }
            )


@openupgrade.migrate()
def migrate(env, version):
    _forward_steps(env)
