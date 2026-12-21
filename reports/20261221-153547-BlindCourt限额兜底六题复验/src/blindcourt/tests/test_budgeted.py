import unittest
from types import SimpleNamespace
from blindcourt.agent import SpecGuidedAgent
from blindcourt.backends import CodexCLIBackend
from blindcourt.board import SharedSpecBoard
from blindcourt.coverage import residuals
from blindcourt.models import BlindSpecInput, EpistemicPartition


class Offline(CodexCLIBackend):
    def _invoke(self, prompt, allow_tools=False):
        self.prompts.append(prompt)
        return "{}"


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.spec = BlindSpecInput(
            "id",
            "Function/Method: a.py:f\nMust return x.\nFunction/Method: a.py:g\nMust reject x.",
            ["a.py:f"],
        )

    def test_advisory(self):
        self.assertEqual(
            residuals(self.spec, EpistemicPartition())[1], ["Must return x."]
        )
        b = SharedSpecBoard(self.spec)
        b.residuals = ["Must return x."]
        self.assertNotIn("residual", str(b.can_submit()[1]))

    def test_local(self):
        b = SharedSpecBoard(self.spec)
        b.verified_clauses = {"a", "b"}
        b.bound_witnesses = [SimpleNamespace(witness_id=x, clause_id=x) for x in "ab"]
        b.witness_verdicts = list(b.bound_witnesses)
        b.mark_spec_updated("a")
        self.assertEqual([v.witness_id for v in b.witness_verdicts], ["b"])
        self.assertEqual(b.verified_clauses, {"b"})

    def test_fallback(self):
        model = Offline()
        model.prompts = []
        code = "def test_example():\n    assert f(1)==127\n"
        r = SpecGuidedAgent(model).run(self.spec, initial_test_code=code)
        self.assertEqual(r.metrics["delivery"], "fallback")
        self.assertEqual(r.acceptance_suite, code)
        self.assertLessEqual(len(model.prompts), 8)
        self.assertNotIn("127", model.prompts[0])
        self.assertIn("input_binding", model.prompts[0])
        self.assertEqual(r.audit_trace[-1]["step"], 8)
