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

    def test_input_type_is_local(self):
        from blindcourt.roles import bind_documented_types, compatible_return

        self.spec = BlindSpecInput(
            "id",
            "Function/Method: a.py:f\nEach input must be an instance of numpy.ndarray.\nFunction/Method: a.py:g\nThe input must be str.",
            ["a.py:f", "a.py:g"],
        )
        f, g = (SimpleNamespace(target_symbol=k, input_type="unknown") for k in "fg")
        bind_documented_types(self.spec, SimpleNamespace(must_hold=[f, g]))
        self.assertFalse(compatible_return(f, "[1.0]"))
        self.assertTrue(compatible_return(g, "'ok'"))
        self.assertFalse(compatible_return(g, "123"))
        self.assertTrue(compatible_return(f, ""))

    def test_unraised(self):
        from blindcourt.runtime import IsolatedRuntime

        code = """import pytest
def test_documented():
    with pytest.raises(ValueError): f(0)
def test_unspecified():
    with pytest.raises(ValueError): g(0)
"""
        self.spec = BlindSpecInput(
            "id",
            "f must raise ValueError on zero. g returns an integer.",
            ["a.py:f", "a.py:g"],
        )

        class Model(Offline):
            def _invoke(self, prompt, allow_tools=False):
                if "Review the supplied pytest.raises" in prompt:
                    return '{"test_documented":{"decision":"required","quote":"f must raise ValueError on zero."},"test_unspecified":{"decision":"unspecified"}}'
                return "{}"

        runtime = IsolatedRuntime(
            lambda d: dict(
                items={
                    name: ["reject", "DID NOT RAISE ValueError"]
                    for name in ("test_documented", "test_unspecified")
                }
            )
        )
        runtime.base_aware = True
        r = SpecGuidedAgent(Model(), sandbox=runtime).run(
            self.spec, initial_test_code=code
        )
        self.assertIn("test_documented", r.protected_f2p_tests)
        self.assertIn("test_documented", r.acceptance_suite)
        self.assertNotIn("test_unspecified", r.acceptance_suite)
        self.assertIn("test_unspecified", r.exploratory_suite)

    def test_sg_import_recovery_without_witness(self):
        from blindcourt.runtime import IsolatedRuntime

        code = "from api import missing as target\ndef build_cases():\n yield dict(args=(),kwargs={})\ndef check_case(case):\n assert target()==1\n"

        class Model(Offline):
            def refine_tests(self, **kw):
                self.details = kw["dof_base_conflicts"]
                return code.replace("missing", "f")

        runtime = IsolatedRuntime(
            lambda d: (
                dict(items={}, collection=["ImportError: missing"])
                if "missing" in d["code"]
                else dict(items={"0": ["pass", ""]}, collection=[])
            ),
            sg=True,
        )
        model = Model()
        model.sg = True
        r = SpecGuidedAgent(model, sandbox=runtime).run(
            self.spec, initial_test_code=code
        )
        self.assertIn("ImportError", str(model.details))
        self.assertIn("import f as target", r.acceptance_suite)
        self.assertTrue(r.verification["collection_ok"])
        self.assertFalse(r.metrics["executed_witnesses"])

    def test_mock_path_feedback(self):
        from blindcourt.runtime import IsolatedRuntime

        code = "def test_call(monkeypatch):\n monkeypatch.setattr(module,'bad',f)\n assert g(1)==1\n"

        class Model(Offline):
            def refine_tests(self, **kw):
                self.details = kw["dof_base_conflicts"]
                return code.replace("'bad'", "'good'")

        runtime = IsolatedRuntime(
            lambda d: dict(
                items={
                    "test_call": ["fail", "AttributeError: bad"]
                    if "'bad'" in d["code"]
                    else ["pass", ""]
                }
            )
        )
        runtime.base_aware = True
        model = Model()
        r = SpecGuidedAgent(model, sandbox=runtime).run(
            self.spec, initial_test_code=code
        )
        self.assertIn("AttributeError", str(model.details))
        self.assertIn("'good'", r.acceptance_suite)

    def test_same_path_second_attempt(self):
        from blindcourt.runtime import IsolatedRuntime

        code = "def test_call(monkeypatch):\n monkeypatch.setattr(module,'bad',f)\n assert g(1)==1\n"

        class Model(Offline):
            attempts = 0

            def refine_tests(self, **kw):
                self.attempts += 1
                return code.replace(
                    "'bad'", "'other'" if self.attempts == 1 else "'good'"
                )

        model = Model()
        runtime = IsolatedRuntime(
            lambda d: dict(
                items={
                    "test_call": ["pass", ""]
                    if "'good'" in d["code"]
                    else ["fail", "AttributeError: bad"]
                }
            )
        )
        runtime.base_aware = True
        r = SpecGuidedAgent(model, sandbox=runtime).run(
            self.spec, initial_test_code=code
        )
        self.assertEqual(model.attempts, 2)
        self.assertIn("'good'", r.acceptance_suite)

    def test_shared_import(self):
        from blindcourt.referee import _extract_test_fingerprints

        code = "from library import f\ndef test_call():\n assert f(1)==1"
        self.assertEqual(
            _extract_test_fingerprints(code),
            _extract_test_fingerprints(code.replace("import f", "import g, f")),
        )
        self.assertNotEqual(
            _extract_test_fingerprints(code),
            _extract_test_fingerprints(code.replace("library", "other")),
        )

    def test_unknown_reason(self):
        from blindcourt.roles import raises_review

        class Model(Offline):
            def _invoke(self, *a):
                return '{"test_a":{"decision":"unknown","reason":"The docs do not document this exception."},"test_b":{"decision":"unknown","reason":"mixed cases, some cases not documented"}}'

        code = "def test_a():\n with pytest.raises(ValueError): f(0)\ndef test_b():\n with pytest.raises(ValueError): g(0)\n"
        self.assertEqual(
            raises_review(Model(), self.spec, code, ["test_a", "test_b"]),
            {"test_a": "explore"},
        )
