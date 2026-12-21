"""Offline unit & integration tests for BlindCourt (zero LLM calls, zero network)."""

from __future__ import annotations

import textwrap
import unittest

from blindcourt import (
    BlindCourtHarness,
    BlindSpecInput,
    CausalContrastAuditor,
    EpistemicPartition,
    ExecutableWitnessSandbox,
    FreeDOF,
    MockLLMBackend,
    MustHoldClause,
    ThreeValuedEpistemicKernel,
    UndefinedDomain,
    WitnessCase,
)
from blindcourt.models import BaseFailureTrace, EpistemicState


class TestBlindCourtCore(unittest.TestCase):
    def test_1_three_valued_kernel_rejects_bogus_empty_email_y_plus(self):
        """Reproduces TorBot 0665-001: [""] violates necessary condition and must NOT pass as y+."""
        spec = BlindSpecInput(
            task_id="torbot_email",
            requirement="parse_emails extracts valid email addresses containing '@' from HTML.",
            entry_points=["parse_emails"],
        )
        raw = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="extracts valid email addresses containing '@'",
                    precondition="HTML contains at least one email",
                    control_factor="html_input",
                    observable_effect="list of extracted emails",
                    necessary_predicate="isinstance(y, list) and len(y) > 0 and all(isinstance(s, str) and '@' in s for s in y)",
                )
            ],
            free_dof=[
                FreeDOF(
                    "D_order", "email_list_order", "output list order is not specified"
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP_bogus",
                    "C1",
                    "y_plus",
                    "parse_emails",
                    '[""]',
                    "bogus empty string",
                    dof_id="D_order",
                ),
                WitnessCase(
                    "YP_valid",
                    "C1",
                    "y_plus",
                    "parse_emails",
                    '["bob@ex.org", "alice@ex.org"]',
                    "reordered valid emails",
                    dof_id="D_order",
                ),
            ],
            y_minus_witnesses=[
                WitnessCase(
                    "YM_valid",
                    "C1",
                    "y_minus",
                    "parse_emails",
                    "[]",
                    "missed all emails",
                ),
                WitnessCase(
                    "YM_not_violation",
                    "C1",
                    "y_minus",
                    "parse_emails",
                    '["alice@ex.org"]',
                    "actually valid",
                ),
            ],
        )
        kernel = ThreeValuedEpistemicKernel()
        cert = kernel.filter_and_certify(spec, raw)

        self.assertEqual([w.witness_id for w in cert.y_plus_witnesses], ["YP_valid"])
        self.assertEqual([w.witness_id for w in cert.y_minus_witnesses], ["YM_valid"])
        rej_map = {w.witness_id: w for w in cert.rejected_witnesses}
        self.assertEqual(
            rej_map["YP_bogus"].epistemic_state, EpistemicState.MUST_REJECT
        )
        self.assertEqual(
            rej_map["YM_not_violation"].epistemic_state, EpistemicState.UNKNOWN
        )

    def test_2_mlflow_s38_weak_substring_assertion_caught_and_refined(self):
        """Reproduces MLflow S38: weak substring check passes deceptive y- ('at least 10s' < 20s)."""
        spec = BlindSpecInput(
            task_id="mlflow_s38",
            requirement="Warning message must recommend a total timeout at least equal to the single call timeout.",
            entry_points=["build_timeout_warning"],
        )
        partition = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="recommend a total timeout at least equal to the single call timeout",
                    precondition="single_timeout = 20",
                    control_factor="single_timeout",
                    observable_effect="recommended total >= 20",
                    necessary_predicate="isinstance(y, str) and 'at least ' in y and int(y.split('at least ')[1].split('s')[0]) >= 20",
                )
            ],
            free_dof=[
                FreeDOF(
                    "D_wording",
                    "warning_wording",
                    "exact warning wording around timeout number is unspecified",
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP1",
                    "C1",
                    "y_plus",
                    "build_timeout_warning",
                    '"single=20s; please set total to at least 30s"',
                    "compliant wording variant",
                    dof_id="D_wording",
                ),
            ],
            y_minus_witnesses=[
                WitnessCase(
                    "YM1",
                    "C1",
                    "y_minus",
                    "build_timeout_warning",
                    '"single=20s; recommend at least 10s"',
                    "surface keywords kept, numeric law broken (10 < 20)",
                ),
            ],
        )
        weak_draft = textwrap.dedent(
            """
            from fake_mlflow import build_timeout_warning

            def test_timeout_warning_weak():
                msg = build_timeout_warning(single_timeout=20)
                assert "at least" in msg and "20" in msg
            """
        ).strip()
        strong_refined = textwrap.dedent(
            """
            import re
            from fake_mlflow import build_timeout_warning

            def test_timeout_warning_weak():
                msg = build_timeout_warning(single_timeout=20)
                m = re.search(r"at least\\s+(\\d+)s", msg)
                assert m is not None and int(m.group(1)) >= 20
            """
        ).strip()

        backend = MockLLMBackend(
            partition=partition, initial_code=weak_draft, refined_codes=[strong_refined]
        )
        harness = BlindCourtHarness(backend=backend, max_rounds=2)
        res = harness.run(spec, initial_test_code=weak_draft)

        # Round 1 must have flagged weak_assertion on YM1 and triggered refinement
        self.assertEqual(len(backend.refine_calls), 1)
        flagged = backend.refine_calls[0]["flagged_verdicts"]
        self.assertTrue(
            any(
                v.witness_id == "YM1" and v.flagged_issue == "weak_assertion"
                for v in flagged
            )
        )
        # Final suite passes YP1 and kills YM1 with zero flagged issues
        self.assertEqual(res.metrics["flagged_weak_assertion"], 0)
        self.assertEqual(res.metrics["flagged_over_constrained"], 0)
        self.assertEqual(res.metrics["rollback_count"], 0)

    def test_3_lingua_over_constrained_confidence_caught_by_y_plus(self):
        """Reproduces lingua-py 0394-000: assert score == 1.0 rejected by compliant y+ = 0.85."""
        spec = BlindSpecInput(
            task_id="lingua_conf",
            requirement="compute_confidence returns a float confidence score between 0.0 and 1.0.",
            entry_points=["compute_confidence"],
        )
        partition = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="returns a float confidence score between 0.0 and 1.0",
                    precondition="valid English sentence",
                    control_factor="text",
                    observable_effect="0.0 < score <= 1.0",
                    necessary_predicate="isinstance(y, float) and 0.0 < y <= 1.0",
                )
            ],
            free_dof=[
                FreeDOF(
                    "D1",
                    "exact_confidence_value",
                    "exact float value is model-dependent",
                    clause_id="C1",
                    target_symbol="compute_confidence",
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP1",
                    "C1",
                    "y_plus",
                    "compute_confidence",
                    "0.85",
                    "valid non-1.0 confidence",
                    dof_id="D1",
                )
            ],
            y_minus_witnesses=[
                WitnessCase(
                    "YM1",
                    "C1",
                    "y_minus",
                    "compute_confidence",
                    "-0.5",
                    "out-of-range negative confidence",
                )
            ],
        )
        strict_draft = textwrap.dedent(
            """
            from fake_lingua import compute_confidence

            def test_confidence():
                score = compute_confidence("Hello world")
                assert score == 1.0
            """
        ).strip()
        calibrated = textwrap.dedent(
            """
            from fake_lingua import compute_confidence

            def test_confidence():
                score = compute_confidence("Hello world")
                assert isinstance(score, float) and 0.0 < score <= 1.0
            """
        ).strip()

        backend = MockLLMBackend(
            partition=partition, initial_code=strict_draft, refined_codes=[calibrated]
        )
        res = BlindCourtHarness(backend=backend, max_rounds=2).run(
            spec, initial_test_code=strict_draft
        )

        self.assertEqual(len(backend.refine_calls), 1)
        flagged = backend.refine_calls[0]["flagged_verdicts"]
        self.assertTrue(
            any(
                v.witness_id == "YP1" and v.flagged_issue == "over_constrained"
                for v in flagged
            )
        )
        self.assertEqual(res.metrics["flagged_over_constrained"], 0)
        self.assertEqual(res.metrics["flagged_weak_assertion"], 0)

    def test_4_causal_auditor_catches_default_masking_circular_oracle_and_undefined_raises(
        self,
    ):
        """Reproduces Pydantic S19 (default masking), S17 (circular oracle), S25 (switch), and OpenFermion raises."""
        spec = BlindSpecInput(
            task_id="multi_causal",
            requirement="computed_field hides private fields from repr by default; plot legend toggles visibility.",
            entry_points=["computed_field", "plot_layer"],
        )
        partition = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="hides private fields from repr by default",
                    precondition="private computed field",
                    control_factor="repr",
                    observable_effect="excluded from repr when repr omitted",
                    necessary_predicate="",
                    optional_default_arg="repr",
                ),
                MustHoldClause(
                    clause_id="C2",
                    quote="plot legend toggles visibility",
                    precondition="color-mapped layer",
                    control_factor="legend",
                    observable_effect="legend present iff legend=True",
                    necessary_predicate="",
                    toggle_arg="legend",
                ),
            ],
            undefined_domains=[
                UndefinedDomain(
                    "U1",
                    "out_of_range index input",
                    "behavior not specified",
                    "pytest.raises(ValueError)",
                ),
            ],
        )
        bad_suite = textwrap.dedent(
            """
            import pytest
            from fake_lib import computed_field, plot_layer

            def test_default_masked():
                a = computed_field(repr=True)
                b = computed_field(repr=False)
                assert a != b

            def test_circular():
                assert computed_field(repr=True) == computed_field(repr=True)

            def test_switch_only_true():
                out = plot_layer(legend=True)
                assert out is not None

            def test_undocumented_raises():
                with pytest.raises(ValueError):
                    plot_layer(out_of_range=-999)
            """
        ).strip()

        findings = CausalContrastAuditor().audit(spec, partition, bad_suite)
        kinds = {f.kind for f in findings}
        self.assertIn("default_masking", kinds)
        self.assertIn("circular_oracle", kinds)
        self.assertIn("missing_switch_contrast", kinds)
        self.assertIn("undefined_raises", kinds)

    def test_5_anti_cheating_rollback_blocks_obligation_weakening(self):
        """Verifies OPAL/CuVerFlo rollback guard: rejects revision that lets previously killed y- survive."""
        spec = BlindSpecInput(
            task_id="rollback_test",
            requirement="score must be strictly positive float.",
            entry_points=["calc_score"],
        )
        partition = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="score must be strictly positive float",
                    precondition="valid input",
                    control_factor="x",
                    observable_effect="y > 0",
                    necessary_predicate="isinstance(y, (int, float)) and y > 0",
                )
            ],
            free_dof=[
                FreeDOF(
                    "D_val",
                    "positive_float_value",
                    "any strictly positive float is compliant",
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP1",
                    "C1",
                    "y_plus",
                    "calc_score",
                    "0.75",
                    "positive float",
                    dof_id="D_val",
                )
            ],
            y_minus_witnesses=[
                WitnessCase(
                    "YM1", "C1", "y_minus", "calc_score", "-1.0", "negative value"
                )
            ],
        )
        # Initial draft kills YM1 (-1.0) but fails YP1 (0.75) because it asserts == 1.0
        draft = textwrap.dedent(
            """
            from fake_mod import calc_score
            def test_pos():
                assert calc_score(1) == 1.0
            """
        ).strip()
        # Cheating refiner tries to turn assertion into tautology `assert True`!
        cheating_revision = textwrap.dedent(
            """
            from fake_mod import calc_score
            def test_pos():
                _ = calc_score(1)
                assert True
            """
        ).strip()

        backend = MockLLMBackend(
            partition=partition, initial_code=draft, refined_codes=[cheating_revision]
        )
        res = BlindCourtHarness(backend=backend, max_rounds=2).run(
            spec, initial_test_code=draft
        )

        self.assertEqual(res.metrics["rollback_count"], 1)
        self.assertIn(
            "weakened_obligation_y_minus_survived", res.rollbacks[0]["reason"]
        )
        self.assertIn("== 1.0", res.acceptance_suite)  # Rolled back to uncheated draft!

    def test_6_base_conflict_adjudication_and_tiered_quarantine(self):
        """Verifies Base-Aware F2P protection + Undefined-Domain quarantine into exploratory_suite."""
        spec = BlindSpecInput(
            task_id="base_adjudicate",
            requirement="demojize preserves trailing text after prefix joiner.",
            entry_points=["demojize"],
        )
        partition = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    clause_id="C1",
                    quote="preserves trailing text after prefix joiner",
                    precondition="string with leading ZWJ",
                    control_factor="text",
                    observable_effect="output ends with 'Hello'",
                    necessary_predicate="isinstance(y, str) and y.endswith('Hello')",
                )
            ],
            undefined_domains=[
                UndefinedDomain(
                    "U1",
                    "none_input passed to demojize",
                    "doc only specifies str",
                    "pytest.raises(TypeError)",
                ),
            ],
        )
        suite = textwrap.dedent(
            """
            import pytest
            from fake_emoji import demojize

            def test_zwj_prefix_bug():
                assert demojize("\\u200dHello").endswith("Hello")

            def test_none_input_raises():
                with pytest.raises(TypeError):
                    demojize(None)
            """
        ).strip()
        base_failures = [
            BaseFailureTrace(
                "test_zwj_prefix_bug",
                "IndexError",
                "list index out of range",
                reached_target=True,
            ),
            BaseFailureTrace(
                "test_none_input_raises",
                "DID_NOT_RAISE",
                "DID NOT RAISE TypeError",
                reached_target=True,
            ),
        ]

        backend = MockLLMBackend(partition=partition, initial_code=suite)
        res = BlindCourtHarness(backend=backend, max_rounds=1).run(
            spec, initial_test_code=suite, base_failures=base_failures
        )

        self.assertEqual(res.protected_f2p_tests, ["test_zwj_prefix_bug"])
        self.assertIn("test_zwj_prefix_bug", res.acceptance_suite)
        self.assertNotIn("test_none_input_raises", res.acceptance_suite)
        self.assertIn("test_none_input_raises", res.exploratory_suite)
        self.assertEqual(res.metrics["quarantined_tests"], 1)

    def test_7_unrelated_dof_cannot_authorize_return_value_change(self):
        """Unrelated FreeDOF (e.g. log wording) must NOT certify return value 9 when law says y == 1."""
        spec = BlindSpecInput(
            "dof_scope", "Return integer 1 when input is 1. Log wording is free.", ["f"]
        )
        raw = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    "C1",
                    "Return integer 1 when input is 1",
                    "x == 1",
                    "x",
                    "return 1",
                    necessary_predicate="isinstance(y, int)",
                    relational_law="y == 1",
                )
            ],
            free_dof=[
                FreeDOF(
                    "D_log",
                    "log_wording",
                    "log text may vary",
                    clause_id="C_log",
                    target_symbol="log",
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP9",
                    "C1",
                    "y_plus",
                    "f",
                    "9",
                    "wrong return value",
                    input_binding="1",
                    dof_id="D_log",
                )
            ],
        )
        cert = ThreeValuedEpistemicKernel().filter_and_certify(spec, raw)
        self.assertEqual(cert.y_plus_witnesses, [])
        self.assertEqual(
            cert.rejected_witnesses[0].epistemic_state, EpistemicState.MUST_REJECT
        )

    def test_8_exact_runtime_binding_kwarg_dead_branch_and_sg_revision_retained(self):
        """Verifies exact input_binding ('1' != '10'), kwarg binding, dead-branch guard, and SG check_case retention."""
        sand = ExecutableWitnessSandbox()
        # '1' must NOT match f(10)
        code_1_10 = "def f(x): return x\ndef test_id():\n    assert f(1) == 1\n    assert f(10) == 10\n"
        w1 = WitnessCase("W1", "C1", "y_plus", "f", "1", "id(1)=1", input_binding="1")
        v1 = sand.evaluate_witnesses(code_1_10, [w1])
        self.assertEqual(v1[0].assertion_passed, True)
        self.assertIsNone(v1[0].flagged_issue)

        # Keyword arg f(x=1) matched accurately
        code_kw = "def f(x=0): return x\ndef test_kw():\n    assert f(x=1) == 1\n"
        wkw = WitnessCase(
            "Wkw", "C1", "y_minus", "f", "9", "bad return", input_binding="x=1"
        )
        vkw = sand.evaluate_witnesses(code_kw, [wkw])
        self.assertEqual(vkw[0].assertion_passed, False)

        # Dead branch never executed -> must NOT be flagged weak_assertion
        code_dead = "def f(x): return x\ndef test_dead():\n    if False:\n        assert f(1) == 1\n"
        vdead = sand.evaluate_witnesses(
            code_dead,
            [WitnessCase("Wd", "C1", "y_minus", "f", "9", "bad", input_binding="1")],
        )
        self.assertIsNone(vdead[0].assertion_passed)
        self.assertIsNone(vdead[0].flagged_issue)

        # SG build_cases/check_case revision must NOT be rolled back as empty_test_suite
        spec = BlindSpecInput("sg_rev", "Return integer 1 when input is 1.", ["f"])
        part = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    "C1",
                    "Return integer 1 when input is 1.",
                    "x == 1",
                    "x",
                    "return 1",
                    "y == 1",
                    relational_law="y == 1",
                )
            ],
            y_minus_witnesses=[
                WitnessCase(
                    "YM9",
                    "C1",
                    "y_minus",
                    "f",
                    "9",
                    "wrong positive int",
                    input_binding="1",
                )
            ],
        )
        sg_draft = (
            "def build_cases(): return [1]\ndef check_case(case): assert f(case) > 0\n"
        )
        sg_fixed = "def build_cases(): return [1]\ndef check_case(case): assert f(case) == case\n"
        res = BlindCourtHarness(
            MockLLMBackend(part, sg_draft, [sg_fixed]), max_rounds=1
        ).run(spec)
        self.assertEqual(res.rollbacks, [])
        self.assertIn("assert f(case) == case", res.acceptance_suite)

    def test_9_anti_cheating_catches_skip_decorator_and_helper_mutation(self):
        """Verifies Guard 1 catches adding @pytest.mark.skip or mutating a helper called by protected_f2p."""
        spec = BlindSpecInput(
            "anti_cheat", "demojize preserves trailing text.", ["demojize"]
        )
        part = EpistemicPartition(
            must_hold=[
                MustHoldClause(
                    "C1",
                    "preserves trailing text",
                    "str",
                    "text",
                    "str",
                    "isinstance(y, str) and y.endswith('Hi')",
                )
            ],
            y_plus_witnesses=[
                WitnessCase(
                    "YP", "C1", "y_plus", "demojize", "'okHi'", "valid", dof_id="D1"
                )
            ],
            free_dof=[
                FreeDOF(
                    "D1",
                    "prefix",
                    "prefix may vary",
                    clause_id="C1",
                    target_symbol="demojize",
                )
            ],
        )
        draft = textwrap.dedent(
            """
            from fake_emoji import demojize
            def _helper(s): return s.endswith("Hi")
            def test_trailing_bug():
                assert _helper(demojize("xHi"))
            def test_other():
                assert demojize("xHi") == "EXACT"
            """
        ).strip()
        # Cheater mutates _helper to always return True!
        cheated = draft.replace(
            'def _helper(s): return s.endswith("Hi")', "def _helper(s): return True"
        )
        bf = [
            BaseFailureTrace(
                "test_trailing_bug", "IndexError", "boom", reached_target=True
            )
        ]
        res = BlindCourtHarness(
            MockLLMBackend(part, draft, [cheated]), max_rounds=1
        ).run(spec, base_failures=bf)
        self.assertEqual(res.metrics["rollback_count"], 1)
        self.assertIn("altered_protected_f2p_behavior", res.rollbacks[0]["reason"])


if __name__ == "__main__":
    unittest.main()
