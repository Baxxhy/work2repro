"""End-to-end contract checks for hard gates, symbolic queries and a blind repair."""

import json
import unittest
from dataclasses import replace, asdict
from blindcourt import (
    AgentAction,
    BlindCourtToolBox,
    BlindSpecInput,
    CausalContrastAuditor,
    EpistemicPartition,
    FreeDOF,
    MockLLMBackend,
    MustHoldClause,
    SharedSpecBoard,
    SpecGuidedAgent,
    SpecMutationVerifier,
    ThreeValuedEpistemicKernel,
    WitnessCase,
)
from blindcourt.coverage import residuals, text_variants, equivalent
from blindcourt.epistemic import HAS_Z3
from blindcourt.roles import blind_packet
from blindcourt.runtime import IsolatedRuntime


def rules():
    text = "Score must be at least 8."
    c = MustHoldClause(
        "C1",
        text,
        "True",
        "x",
        "score",
        "",
        "y >= 8",
        value_type="int",
        target_symbol="f",
        input_binding="1",
    )
    return BlindSpecInput("demo", text, ["f"]), c


class Controls(unittest.TestCase):
    def test_unclaimed_and_ignored_example(self):
        s, c = rules()
        s = replace(
            s,
            requirement=s.requirement
            + "\nIt must return an integer.\nExamples:\nIt must be 99.",
        )
        p = EpistemicPartition([c])
        self.assertEqual(residuals(s, p)[1], ["It must return an integer."])
        edits = list(text_variants(s.requirement))
        self.assertTrue(any(k == "change" for k, _, _ in edits))
        self.assertFalse(any("99" in span for _, span, _ in edits))
        self.assertTrue(equivalent(p, p))

    def test_packet_has_arguments_only(self):
        s, c = rules()
        code = """def build_cases():yield {'args': (4,), 'kwargs': {'enabled':False}}
def check_case(case):assert target(*case['args'],**case['kwargs']) == 739
"""
        req = blind_packet(
            s, EpistemicPartition([replace(c, target_symbol="target")]), code
        )
        payload = json.dumps(asdict(req))
        self.assertNotIn("739", payload)
        self.assertNotIn("assert", payload)
        self.assertEqual(
            json.loads(req.calls_json)[0]["input_binding"], "4, enabled=False"
        )

    def test_same_receiver_and_input(self):
        s, c = rules()
        p = EpistemicPartition([replace(c, toggle_arg="t", optional_default_arg="t")])

        def audit(body):
            return {
                x.kind
                for x in CausalContrastAuditor().audit(s, p, "def test_x():\n " + body)
            }

        self.assertEqual(
            audit("f(3,t=True); f(4,t=False); f(2)"),
            {"missing_switch_contrast", "default_masking"},
        )
        self.assertFalse(audit("f(3,t=True); f(3,t=False); f(3)"))

    def test_empty_binding(self):
        _, c = rules()
        w = WitnessCase("t", "C1", "y_minus", "f", "7", "boundary", "")
        kernel = ThreeValuedEpistemicKernel()
        self.assertTrue(
            kernel._check_precondition(replace(c, precondition="len(args)==0"), w)
        )
        self.assertFalse(
            kernel._check_precondition(replace(c, precondition="len(args)==1"), w)
        )

    def test_failed_or_unknown_never_submits(self):
        s, c = rules()
        p = EpistemicPartition([c])
        board = SharedSpecBoard(s, p, "def test_score():assert f(1)>=8")
        rt = IsolatedRuntime(lambda packet: dict(items={}, collection=["ImportError"]))
        box = BlindCourtToolBox(
            board, MockLLMBackend(p), sandbox=rt, blind_judge=lambda *a: None
        )
        for i, t in enumerate(
            ["verify_spec_with_z3", "run_counterfactual_probe", "submit"]
        ):
            box.execute(AgentAction(t), i)
        self.assertFalse(box.submitted)
        self.assertFalse(board.covered)
        self.assertFalse(board.verified_clauses)

    def test_untrusted_repair_cannot_erase_a_law_with_prose(self):
        s, c = rules()
        p = EpistemicPartition([c])
        board = SharedSpecBoard(s, p)
        box = BlindCourtToolBox(board, MockLLMBackend(p))
        r = box.execute(
            AgentAction(
                "update_shared_spec",
                dict(clause_id="C1", relational_law="score must be positive"),
            ),
            1,
        )
        self.assertFalse(r.ok)
        self.assertEqual(c.relational_law, "y >= 8")

    @unittest.skipUnless(HAS_Z3, "install z3-solver")
    def test_trigger_and_output_are_distinct(self):
        s, c = rules()
        text = "An input shorter than eight must be rejected."
        c = replace(
            c,
            quote=text,
            input_type="int",
            input_domain="x >= 0",
            precondition="x <= 8",
            input_binding="7",
            value_type="bool",
            relational_law="y == False",
        )

        class ReadText:
            def batch(self, req, qs):
                self.questions = qs
                return [("x 8" in q or "False" in q) for q in qs]

        j = ReadText()
        r = SpecMutationVerifier().verify_clause(replace(s, requirement=text), c, j)
        self.assertTrue(r.used_z3)
        self.assertFalse(r.is_valid)
        self.assertTrue(
            any(m["input_binding"] == "8" and m["value"] is True for m in r.mismatches)
        )
        self.assertNotIn("<=", str(j.questions))

    @unittest.skipUnless(HAS_Z3, "install z3-solver")
    def test_unsat_pruned_overwide_revoked(self):
        s, c = rules()
        c = replace(
            c,
            necessary_predicate="y <= 10",
            sufficient_predicate="y >= 8",
            domain="y >= 9",
        )
        r = SpecMutationVerifier().verify_clause(s, c, lambda r, q, y: y <= 10)
        self.assertTrue(r.is_valid)
        self.assertTrue(r.revoked_sufficient)
        self.assertGreater(r.pruned, 0)
        self.assertTrue(all(b.value >= 9 for b in r.boundary_probes))

    @unittest.skipUnless(HAS_Z3, "install z3-solver")
    def test_repair_invalidation_and_role_isolation(self):
        s, c = rules()
        part = EpistemicPartition(
            [c], [FreeDOF("D", "score", "any value >= 8", "C1", "f", "return")]
        )
        code = "def test_score(): assert f(1)==8"
        fixed = "def test_score(): assert f(1)>=8"

        class B(MockLLMBackend):
            def propose_side(self, req, positive, disclosed):
                assert disclosed is None and "test_score" not in str(req)
                return [
                    WitnessCase(
                        "D" if positive else "N",
                        "C1",
                        "y_plus" if positive else "y_minus",
                        "f",
                        "9" if positive else "7",
                        "check",
                        "1",
                        "D" if positive else None,
                    )
                ]

        b = B(part, initial_code=code)

        def decide(obs, tools):
            if not obs["clauses"]:
                return AgentAction("call_blind_challenger")
            if "audit_residuals_required" in obs["submit_blockers"]:
                return AgentAction("audit_residuals")
            if not obs["verified_evidence"]:
                return AgentAction("verify_spec_with_z3")
            if not obs["has_test_code"]:
                return AgentAction("author_tests")
            if "positive" not in obs["roles"]:
                return AgentAction("call_defender")
            if "negative" not in obs["roles"]:
                return AgentAction("call_attacker")
            if not obs["probed_since_last_edit"]:
                return AgentAction("run_counterfactual_probe")
            if obs["open_conflicts"]:
                return AgentAction("edit_test", {"new_code": fixed})
            return AgentAction("submit")

        result = SpecGuidedAgent(
            b, policy=decide, blind_judge=lambda r, q, y: y >= 8
        ).run(s)
        self.assertTrue(result.metrics["submitted_cleanly"], result.metrics)
        self.assertTrue(result.metrics["effective_revision"])
        self.assertEqual(result.acceptance_suite, fixed)
        self.assertEqual(
            [a["tool"] for a in result.audit_trace].count("run_counterfactual_probe"), 2
        )

    def test_public_method_is_not_any_method(self):
        from blindcourt.roles import method_targets

        s = BlindSpecInput("method", "Public entry", ["pkg.py:Writer.append"])
        names = method_targets("a=Writer()\nb=Reader()", "append", s)
        self.assertEqual(names, {"a.append"})
        self.assertFalse(method_targets("a=Writer()\na=Reader()", "append", s))

    def test_observations_are_scoped_to_the_input(self):
        from blindcourt.models import BaseFailureTrace, ConflictVerdict
        from blindcourt.referee import BlindCourtHarness

        _, c = rules()
        p = EpistemicPartition([replace(c, precondition="x == 1")])
        h = BlindCourtHarness(MockLLMBackend(p))
        row = BaseFailureTrace(
            "test_value", "AssertionError", "wrong", "7", True, "f", "return", "1"
        )
        for trace, expected in [
            (row, ConflictVerdict.PROTECTED_F2P),
            (replace(row, input_binding="2"), ConflictVerdict.UNKNOWN),
            (replace(row, target_symbol="wrong"), ConflictVerdict.UNKNOWN),
            (replace(row, observable="exception"), ConflictVerdict.UNKNOWN),
        ]:
            self.assertEqual(
                h.adjudicate_base_conflicts(p, [trace], [])["test_value"], expected
            )

    def test_dof_cannot_change_channel(self):
        s, c = rules()
        pos = WitnessCase("p", "C1", "y_plus", "f", "10", "test", "1", "d")
        d = FreeDOF("d", "message", "provided", "C1", "f", "log")
        part = EpistemicPartition([c], [d], y_plus_witnesses=[pos])
        result = ThreeValuedEpistemicKernel().filter_and_certify(s, part)
        self.assertFalse(result.y_plus_witnesses)

    def test_fingerprint_tracks_constants_and_module_skip(self):
        from blindcourt.referee import _extract_test_fingerprints as fps

        a = "LIMIT = 8\ndef test_s(): assert f(1) >= LIMIT"
        self.assertNotEqual(fps(a), fps(a.replace("8", "7")))
        self.assertNotEqual(fps(a), fps("pytestmark=pytest.mark.skip\n" + a))

    @unittest.skipUnless(HAS_Z3, "install z3-solver")
    def test_key_predicates_and_incomplete_map(self):
        s, c = rules()
        text = "The saved state must exclude both alpha and beta."
        c = replace(
            c,
            quote=text,
            domain="isinstance(y, dict)",
            value_type="object",
            necessary_predicate="'alpha' not in y and 'beta' not in y",
            relational_law="",
        )
        check = SpecMutationVerifier().verify_clause(
            replace(s, requirement=text),
            c,
            lambda r, q, v: "alpha" not in v and "beta" not in v,
        )
        self.assertTrue(check.used_z3 and check.is_valid)
        self.assertFalse(check.generated_y_plus)
        self.assertTrue(any("'alpha'" in w.value_expr for w in check.generated_y_minus))
        self.assertTrue(any("'beta'" in w.value_expr for w in check.generated_y_minus))

    @unittest.skipUnless(HAS_Z3, "install z3-solver")
    def test_literal_alignment_rechecks_exact_keys(self):
        text = "State must exclude the 'cache_key' property."
        s, c = rules()
        c = replace(
            c,
            quote=text,
            domain="isinstance(y, dict)",
            value_type="dict",
            necessary_predicate="' cache_key' not in y",
            relational_law="",
        )
        board = SharedSpecBoard(replace(s, requirement=text), EpistemicPartition([c]))
        box = BlindCourtToolBox(
            board,
            MockLLMBackend(board.partition),
            blind_judge=lambda r, q, v: "cache_key" not in v,
        )
        self.assertFalse(box.execute(AgentAction("verify_spec_with_z3"), 1).ok)
        self.assertIn("literal_alignment", board.reports["C1"]["reason"])
        self.assertTrue(
            box.execute(
                AgentAction(
                    "update_shared_spec", dict(clause_id="C1", align_literals=True)
                ),
                2,
            ).ok
        )
        self.assertFalse(board.verified_clauses)
        self.assertTrue(box.execute(AgentAction("verify_spec_with_z3"), 3).ok)
