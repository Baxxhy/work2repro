"""Offline unit & integration tests for SpecMutationVerifier, SharedSpecBoard, and SpecGuidedAgent."""

from __future__ import annotations

import textwrap
import unittest

from blindcourt import (
    AgentAction,
    BlindCourtToolBox,
    BlindSpecInput,
    EpistemicPartition,
    MockLLMBackend,
    MustHoldClause,
    SharedSpecBoard,
    SpecGuidedAgent,
    SpecMutationVerifier,
)


class TestSpecGuidedAgent(unittest.TestCase):
    def test_1_spec_verifier_catches_distorted_boundary_and_synthesizes_witnesses(self):
        """Part 1: catches '0 < y <= 100' distorting '0 to 100 inclusive' at tight boundary y = 0."""
        spec = BlindSpecInput(
            task_id="score_bounds",
            requirement="The returned score must be between 0 and 100 inclusive.",
            entry_points=["compute_score"],
        )
        # Distorted formula: strictly > 0 instead of >= 0
        wrong_clause = MustHoldClause(
            clause_id="C1",
            quote="between 0 and 100 inclusive",
            precondition="valid input",
            control_factor="x",
            observable_effect="return",
            necessary_predicate="isinstance(y, (int, float))",
            relational_law="0 < y <= 100",
        )
        # Blind NL judge knows ONLY the true NL semantics (0 <= y <= 100)
        blind_judge = lambda req, q, v: (
            (0 <= v <= 100) if isinstance(v, (int, float)) else None
        )

        verifier = SpecMutationVerifier()
        rep_wrong = verifier.verify_clause(
            spec, wrong_clause, blind_judge=blind_judge, target_symbol="compute_score"
        )
        self.assertFalse(rep_wrong.is_valid)
        self.assertTrue(
            any(
                m["value"] == 0
                and m["spec_says"] == "forbidden"
                and m["nl_says"] == "allowed"
                for m in rep_wrong.mismatches
            )
        )

        # Fixed formula: 0 <= y <= 100 -> valid, automatically synthesizes boundary y+ (0, 100) and y- (-1, 101)
        fixed_clause = MustHoldClause(
            clause_id="C1",
            quote="between 0 and 100 inclusive",
            precondition="valid input",
            control_factor="x",
            observable_effect="return",
            necessary_predicate="isinstance(y, (int, float))",
            relational_law="0 <= y <= 100",
        )
        rep_ok = verifier.verify_clause(
            spec, fixed_clause, blind_judge=blind_judge, target_symbol="compute_score"
        )
        self.assertTrue(rep_ok.is_valid)
        yp_vals = {w.value_expr for w in rep_ok.generated_y_plus}
        ym_vals = {w.value_expr for w in rep_ok.generated_y_minus}
        self.assertIn("0", yp_vals)
        self.assertIn("100", yp_vals)
        self.assertIn("-1", ym_vals)
        self.assertIn("101", ym_vals)

    def test_2_autonomous_agent_dynamic_spec_backtrack_and_test_repair(self):
        """End-to-End Agent: detects distorted spec via Z3 boundary check, backtracks to fix spec, then fixes buggy test."""
        spec = BlindSpecInput(
            task_id="score_e2e",
            requirement="The returned score must be between 0 and 100 inclusive.",
            entry_points=["compute_score"],
        )
        # Initial partition has a distorted formula (0 < y <= 100)
        distorted_part = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="between 0 and 100 inclusive",
                    precondition="valid input",
                    control_factor="x",
                    observable_effect="return",
                    necessary_predicate="isinstance(y, (int, float))",
                    relational_law="0 < y <= 100",
                )
            ]
        )
        # Buggy initial test: 0 < score <= 110 (both too strict at 0 AND too weak at 101!)
        buggy_test = textwrap.dedent(
            """
            from fake_pkg import compute_score
            def test_score_range():
                score = compute_score(1)
                assert 0 < score <= 110
            """
        ).strip()
        fixed_test = textwrap.dedent(
            """
            from fake_pkg import compute_score
            def test_score_range():
                score = compute_score(1)
                assert 0 <= score <= 100
            """
        ).strip()

        blind_judge = lambda req, q, v: (
            (0 <= v <= 100) if isinstance(v, (int, float)) else None
        )

        # Autonomous policy that reacts dynamically to board.open_conflicts
        def policy(obs, tools):
            if not obs["clauses"]:
                return AgentAction("call_blind_challenger")
            # If Part 1 flagged a spec_boundary_mismatch, dynamically backtrack to update_shared_spec!
            spec_mm = [
                c
                for c in obs["open_conflicts"]
                if c["kind"] == "spec_boundary_mismatch"
            ]
            if spec_mm:
                return AgentAction(
                    "update_shared_spec",
                    {
                        "clause_id": spec_mm[0]["clause_id"],
                        "relational_law": "0 <= y <= 100",
                    },
                    rationale="fix boundary distortion at y=0",
                )
            unverified = [
                c["clause_id"]
                for c in obs["clauses"]
                if not c["verified"] or c["stale"]
            ]
            if unverified:
                return AgentAction("verify_spec_with_z3", {"clause_id": unverified[0]})
            if not obs["has_test_code"]:
                return AgentAction("author_tests")
            if not obs["probed_since_last_edit"]:
                return AgentAction("run_counterfactual_probe")
            if any(
                c["kind"] in {"over_constrained", "weak_assertion"}
                for c in obs["open_conflicts"]
            ):
                return AgentAction("edit_test")
            return AgentAction("submit")

        backend = MockLLMBackend(
            partition=distorted_part,
            initial_code=buggy_test,
            refined_codes=[fixed_test],
        )
        agent = SpecGuidedAgent(
            backend=backend,
            mode="agent",
            policy=policy,
            blind_judge=blind_judge,
            max_steps=10,
        )
        res = agent.run(spec)

        self.assertTrue(res.metrics["submitted_cleanly"])
        self.assertEqual(res.metrics["spec_backtracks"], 1)
        self.assertEqual(res.metrics["remaining_blocking_conflicts"], 0)
        self.assertIn("0 <= score <= 100", res.acceptance_suite)

    def test_3_workflow_ablation_cannot_backtrack_when_spec_is_distorted(self):
        """Ablation contrast: Fixed Workflow (no spec backtracking) fails Submit Gate when spec is distorted."""
        spec = BlindSpecInput(
            task_id="workflow_vs_agent",
            requirement="The returned score must be between 0 and 100 inclusive.",
            entry_points=["compute_score"],
        )
        distorted_part = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="between 0 and 100 inclusive",
                    precondition="valid input",
                    control_factor="x",
                    observable_effect="return",
                    necessary_predicate="isinstance(y, (int, float))",
                    relational_law="0 < y <= 100",
                )
            ]
        )
        buggy_test = "from fake_pkg import compute_score\ndef test_s():\n    assert 0 < compute_score(1) <= 110\n"
        blind_judge = lambda req, q, v: (
            (0 <= v <= 100) if isinstance(v, (int, float)) else None
        )

        backend = MockLLMBackend(
            partition=distorted_part,
            initial_code=buggy_test,
            refined_codes=[buggy_test],
        )
        wf = SpecGuidedAgent(
            backend=backend, mode="workflow", blind_judge=blind_judge, max_steps=8
        )
        res = wf.run(spec)

        self.assertFalse(res.metrics["submitted_cleanly"])
        self.assertEqual(res.metrics["spec_backtracks"], 0)
        self.assertGreater(res.metrics["remaining_blocking_conflicts"], 0)

    def test_4_submit_gate_and_anti_cheating_tool_guard(self):
        """Submit Gate blocks premature submission; edit_test blocks cheating `assert True`."""
        spec = BlindSpecInput(
            "gate_check",
            "Score must be between 0 and 100 inclusive.",
            ["compute_score"],
        )
        part = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    "C1",
                    "between 0 and 100 inclusive",
                    "valid",
                    "x",
                    "return",
                    "isinstance(y, (int, float))",
                    relational_law="0 <= y <= 100",
                )
            ]
        )
        draft = "from fake_pkg import compute_score\ndef test_s():\n    assert 0 < compute_score(1) <= 100\n"
        board = SharedSpecBoard(spec, initial_partition=part, initial_test_code=draft)
        toolbox = BlindCourtToolBox(
            board=board,
            backend=MockLLMBackend(part),
            blind_judge=lambda r, q, y: 0 <= y <= 100,
        )

        # Premature submit before verify_spec_with_z3 and probe -> REJECTED
        r_sub1 = toolbox.execute(AgentAction("submit"), step=1)
        self.assertFalse(r_sub1.ok)
        self.assertIn("submit_gate_rejected", r_sub1.summary)

        # Verify spec + probe -> catches over_constrained at score=0
        self.assertTrue(toolbox.execute(AgentAction("verify_spec_with_z3"), step=2).ok)
        self.assertTrue(
            toolbox.execute(AgentAction("run_counterfactual_probe"), step=3).ok
        )
        self.assertGreater(len(board.blocking_conflicts()), 0)

        # Cheating edit_test (`assert True`) -> REJECTED by anti-cheating rollback guard!
        cheated = "from fake_pkg import compute_score\ndef test_s():\n    _ = compute_score(1)\n    assert True\n"
        r_cheat = toolbox.execute(
            AgentAction("edit_test", {"new_code": cheated}), step=4
        )
        self.assertFalse(r_cheat.ok)
        self.assertIn("rollback_rejected", r_cheat.summary)


if __name__ == "__main__":
    unittest.main()
