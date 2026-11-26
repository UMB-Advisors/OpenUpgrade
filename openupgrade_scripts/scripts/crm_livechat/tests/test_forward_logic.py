"""Unit tests for the crm_livechat forward-step helpers, without an Odoo database.

The script under test is 20.0.1.0/post-migration.py, loaded with a stub for
openupgradelib. Records are plain Python fakes with the attributes the helpers read.
Run: python3 tests/test_forward_logic.py (from the crm_livechat directory).
"""

import importlib.util
import os
import sys
import types
import unittest

openupgradelib = types.ModuleType("openupgradelib")
openupgradelib.openupgrade = types.SimpleNamespace(
    migrate=lambda *args, **kwargs: (lambda func: func),
    get_legacy_name=lambda name: "old_" + name,
    logged_query=lambda *args, **kwargs: None,
)
sys.modules["openupgradelib"] = openupgradelib

_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "20.0.1.0", "post-migration.py")
_spec = importlib.util.spec_from_file_location("pm", _SCRIPT)
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)


class Ref:
    def __init__(self, id_):
        self.id = id_


class Ids(list):
    @property
    def ids(self):
        return list(self)


class Answer:
    def __init__(self, id_, question_id):
        self.id = id_
        self.script_step_id = Ref(question_id)


class Records(list):
    def filtered(self, func):
        return Records(s for s in self if func(s))

    def browse(self, id_):
        return next(s for s in self if s.id == id_)

    def __getitem__(self, key):
        if isinstance(key, slice):
            return Records(list.__getitem__(self, key))
        return list.__getitem__(self, key)


class Step:
    def __init__(self, id_, sequence, step_type, triggers=None, answers=()):
        """triggers: {question step id: [answer ids of that question]}"""
        self.id = id_
        self.sequence = sequence
        self.step_type = step_type
        self.chatbot_script_id = Ref(1)
        self.triggering_answer_ids = [
            Answer(answer_id, question_id)
            for question_id, answer_ids in (triggers or {}).items()
            for answer_id in answer_ids
        ]
        self.answer_ids = Ids(answers)


def _steps(*items):
    return Records(items)


class _Counter:
    """Replaces the module's sorted() to count the work _forward_alternatives does"""

    def __init__(self):
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        return sorted(*args, **kwargs)


class TestWelcomeEndingLead(unittest.TestCase):
    def test_lead_after_welcome_gets_no_forward_and_a_warning(self):
        welcome = Step(1, 1, "text")
        lead = Step(2, 5, "create_lead", triggers={3: [30]})
        question = Step(3, 2, "question_selection", answers=[30, 31])
        steps = _steps(welcome, lead, question)
        with self.assertLogs(pm._logger, level="WARNING") as logs:
            result = pm._forward_alternatives(lead, steps)
        self.assertEqual(result, [])
        self.assertTrue(any("Step 2" in line for line in logs.output), logs.output)


class TestCyclicTriggers(unittest.TestCase):
    def test_trigger_cycle_gives_cannot_tell(self):
        # A is triggered by an answer of B, B by an answer of A
        question_a = Step(300, 10, "question_selection", triggers={310: [311]}, answers=[301, 302])
        question_b = Step(310, 11, "question_selection", triggers={300: [301]}, answers=[311, 312])
        steps = _steps(question_a, question_b)
        self.assertIsNone(pm._unmatched(question_a, steps))

    def test_chain_without_cycle_is_unchanged(self):
        # C is triggered by an answer of B, B by an answer of A, A is not triggered
        a = Step(400, 10, "question_selection", answers=[401, 402])
        b = Step(410, 11, "question_selection", triggers={400: [401]}, answers=[411, 412])
        c = Step(420, 12, "question_selection", triggers={410: [411]}, answers=[421, 422])
        steps = _steps(a, b, c)
        result = pm._unmatched(c, steps)
        self.assertEqual(result, [(410, {412}), (400, {402})])


class TestAlternativeCap(unittest.TestCase):
    def _lead_with_tied_siblings(self, sibling_count):
        """A lead (sequence 50) tied with earlier siblings (id 10+). Each sibling is
        triggered by one answer of each of two questions, so it has two options and the
        combinations double with every sibling."""
        steps = [Step(1, 1, "text")]
        siblings = []
        for index in range(sibling_count):
            sibling_id = 10 + index
            questions = []
            for slot in range(2):
                question_id = 200 + index * 2 + slot
                # a sequence of its own: a question tied with another would be unmatched
                steps.append(
                    Step(
                        question_id,
                        1000 + question_id,
                        "question_selection",
                        answers=[question_id * 10 + k for k in range(3)],
                    )
                )
                questions.append(question_id)
            siblings.append(
                Step(
                    sibling_id,
                    50,
                    "question_selection",
                    triggers={q: [q * 10] for q in questions},
                )
            )
        lead_question = Step(900, 10, "question_selection", answers=[9000, 9001])
        steps.append(lead_question)
        lead = Step(100, 50, "create_lead", triggers={900: [9000]})
        steps.append(lead)
        return lead, _steps(*steps, *siblings)

    def test_overflow_gives_lead_triggers_and_stays_bounded(self):
        lead, steps = self._lead_with_tied_siblings(10)  # 2**10 = 1024 combinations
        counter = _Counter()
        pm.sorted = counter
        try:
            with self.assertLogs(pm._logger, level="WARNING"):
                result = pm._forward_alternatives(lead, steps)
        finally:
            del pm.sorted
        self.assertEqual(result, [{900: {9000}}])
        self.assertLessEqual(counter.calls, 50, f"{counter.calls} sorted() calls")

    def test_within_the_cap_every_combination_is_kept(self):
        lead, steps = self._lead_with_tied_siblings(3)  # 2**3 = 8 combinations
        result = pm._forward_alternatives(lead, steps)
        self.assertEqual(len(result), 8)
        self.assertTrue(all(len(alternative) == 4 for alternative in result))

    def test_shared_question_narrows_to_the_lead_answers(self):
        # the sibling is triggered on the lead's question by an answer the lead does not
        # trigger on: the sibling's option is the other answers, which the lead keeps
        lead_question = Step(900, 10, "question_selection", answers=[9000, 9001, 9002])
        sibling = Step(10, 50, "question_selection", triggers={900: [9002]})
        lead = Step(100, 50, "create_lead", triggers={900: [9000]})
        steps = _steps(Step(1, 1, "text"), lead_question, sibling, lead)
        self.assertEqual(pm._forward_alternatives(lead, steps), [{900: {9000}}])

    def test_shared_question_with_no_survivor_gives_no_forward(self):
        lead_question = Step(900, 10, "question_selection", answers=[9000, 9001])
        sibling = Step(10, 50, "question_selection", triggers={900: [9000]})
        lead = Step(100, 50, "create_lead", triggers={900: [9000]})
        steps = _steps(Step(1, 1, "text"), lead_question, sibling, lead)
        self.assertEqual(pm._forward_alternatives(lead, steps), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
