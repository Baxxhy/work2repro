"""Design Point 3: Information-Isolated Referee Harness (BlindCourtHarness).

Orchestrates:
1. Blindfolded Devil's Advocate + Saboteur -> ThreeValuedEpistemicKernel
2. Causal Contrastive Test Author (or frozen draft from full Codex)
3. Executable y+/y- Witness Injection + Causal AST Audit
4. Optional Base-Aware Conflict Adjudication (with Blind-First Oracle Lock)
5. Anti-Cheating Non-Regression Rollback Guard (forbids deleting protected F2P
   tests or weakening assertions so previously killed y- witnesses survive)
6. Tiered Suite Partitioning (Acceptance Suite vs Exploratory Suite)
"""

from __future__ import annotations

import ast
from typing import Any, Dict, List, Optional, Set, Tuple

from .backends import LLMBackend
from .causal import CausalContrastAuditor, ExecutableWitnessSandbox
from .epistemic import ThreeValuedEpistemicKernel, _safe_eval_expr
from .models import (
    BaseFailureTrace,
    BlindSpecInput,
    CausalAuditFinding,
    ClauseVerdict,
    ConflictVerdict,
    EpistemicPartition,
    HarnessResult,
    WitnessCase,
)


def _extract_test_fingerprints(code: str) -> Dict[str, str]:
    """Return full AST fingerprint (decorators + args + body + referenced module helpers)
    for pytest test_* functions AND SpecGuardBench build_cases/check_case entries.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {}

    module_defs: Dict[str, ast.AST] = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            module_defs[n.name] = n
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for alias in n.names:
                # Only the binding used by the test is a dependency. Adding an
                # unrelated import to the same statement leaves that binding intact.
                isolated = (
                    ast.ImportFrom(module=n.module, names=[alias], level=n.level)
                    if isinstance(n, ast.ImportFrom)
                    else ast.Import(names=[alias])
                )
                module_defs[alias.asname or alias.name.split(".")[0]] = isolated
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for target in n.targets if isinstance(n, ast.Assign) else [n.target]:
                if isinstance(target, ast.Name):
                    module_defs[target.id] = n

    def _referenced_helpers(fn_node: ast.AST) -> List[str]:
        seen: Set[str] = set()
        queue: List[ast.AST] = [fn_node]
        while queue:
            cur = queue.pop()
            for sub in ast.walk(cur):
                if (
                    isinstance(sub, ast.Name)
                    and sub.id in module_defs
                    and sub.id not in seen
                ):
                    seen.add(sub.id)
                    queue.append(module_defs[sub.id])
        return [
            f"{name}:{ast.dump(module_defs[name], include_attributes=False)}"
            for name in sorted(seen)
        ]

    fingerprints: Dict[str, str] = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.name.startswith("test_") or n.name in {
                "build_cases",
                "check_case",
                "observe",
                "accept",
            }:
                fn_dump = ast.dump(n, include_attributes=False)
                helpers = "|".join(_referenced_helpers(n))
                if "pytestmark" in module_defs:
                    helpers += ast.dump(module_defs["pytestmark"])
                fingerprints[n.name] = f"{fn_dump}||{helpers}"
    return fingerprints


def split_tiered_suites(
    test_code: str,
    quarantine_tests: Set[str],
    quarantine_reasons: Dict[str, str],
) -> Tuple[str, str]:
    """Split a pytest module into Acceptance Suite and Exploratory Suite, preserving imports."""
    if not quarantine_tests:
        return test_code, ""
    tree = ast.parse(test_code)
    lines = test_code.splitlines()

    def _slice(node: ast.AST) -> str:
        start = getattr(node, "lineno", 1) - 1
        end = getattr(node, "end_lineno", start + 1)
        if getattr(node, "decorator_list", None):
            start = min(start, min(d.lineno - 1 for d in node.decorator_list))
        return "\n".join(lines[start:end])

    shared_header: List[str] = []
    accept_blocks: List[str] = []
    explore_blocks: List[str] = []

    for node in tree.body:
        if isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef)
        ) and node.name.startswith("test_"):
            src = _slice(node)
            if node.name in quarantine_tests:
                reason = quarantine_reasons.get(
                    node.name, "undefined_domain_or_unknown"
                )
                explore_blocks.append(f"# [BlindCourt Quarantine] {reason}\n{src}")
            else:
                accept_blocks.append(src)
        else:
            shared_header.append(_slice(node))

    header_str = "\n".join(shared_header).strip()
    accept_code = (
        (header_str + "\n\n" + "\n\n".join(accept_blocks)).strip() + "\n"
        if accept_blocks
        else ""
    )
    explore_code = (
        (header_str + "\n\n" + "\n\n".join(explore_blocks)).strip() + "\n"
        if explore_blocks
        else ""
    )
    return accept_code, explore_code


class BlindCourtHarness:
    """Deterministic Referee Harness enforcing isolation, causal witnesses, and anti-cheating guards."""

    def __init__(
        self,
        backend: LLMBackend,
        kernel: Optional[ThreeValuedEpistemicKernel] = None,
        auditor: Optional[CausalContrastAuditor] = None,
        sandbox: Optional[ExecutableWitnessSandbox] = None,
        max_rounds: int = 2,
    ) -> None:
        self.backend = backend
        self.kernel = kernel or ThreeValuedEpistemicKernel()
        self.auditor = auditor or CausalContrastAuditor()
        self.sandbox = sandbox or ExecutableWitnessSandbox()
        self.max_rounds = max_rounds

    def adjudicate_base_conflicts(
        self,
        partition: EpistemicPartition,
        base_failures: List[BaseFailureTrace],
        causal_findings: List[CausalAuditFinding],
        witness_verdicts: Optional[List[ClauseVerdict]] = None,
    ) -> Dict[str, ConflictVerdict]:
        """Classify Base runtime failures against the blind-locked EpistemicPartition."""
        verdicts: Dict[str, ConflictVerdict] = {}
        undef_tests = {
            f.test_name for f in causal_findings if f.kind == "undefined_raises"
        }
        over_constrained_tests = {
            v.test_name
            for v in (witness_verdicts or [])
            if v.flagged_issue == "over_constrained"
        }

        def _test_matches_clause(tname: str, clause) -> bool:
            toks = [t for t in clause.quote.lower().split() if len(t) >= 4]
            tlow = tname.lower()
            return any(t in tlow for t in toks) or (
                clause.control_factor.lower() in tlow
                and len(clause.control_factor) >= 3
            )

        for bf in base_failures:
            if not bf.reached_target:
                verdicts[bf.test_name] = ConflictVerdict.PRE_TARGET_HYGIENE
                continue

            if bf.test_name in undef_tests and bf.exception_type in {
                "Failed",
                "AssertionError",
                "DID_NOT_RAISE",
            }:
                verdicts[bf.test_name] = ConflictVerdict.UNDEFINED_QUARANTINE
                continue

            # Check if Base's observed value violates ANY certified MustHold necessary predicate
            violated_must_hold = False
            if (
                bf.observed_value_repr is not None
                and bf.target_symbol
                and bf.observable
            ):
                ok_v, y_val, _ = _safe_eval_expr(bf.observed_value_repr)
                if ok_v:
                    for clause in partition.must_hold:
                        if (
                            clause.target_symbol != bf.target_symbol
                            or clause.observable != bf.observable
                        ):
                            continue
                        w = WitnessCase(
                            "base",
                            clause.clause_id,
                            "y_minus",
                            bf.target_symbol,
                            bf.observed_value_repr,
                            "base",
                            bf.input_binding,
                            observable=bf.observable,
                        )
                        if self.kernel._check_precondition(clause, w) is not True:
                            continue
                        for law in (clause.necessary_predicate, clause.relational_law):
                            if not law:
                                continue
                            ok_p, holds, _ = _safe_eval_expr(law, {"y": y_val})
                            if ok_p and holds is False:
                                violated_must_hold = True
                                break

            matched_clause = any(
                _test_matches_clause(bf.test_name, c) for c in partition.must_hold
            )

            if violated_must_hold:
                verdicts[bf.test_name] = ConflictVerdict.PROTECTED_F2P
            elif (
                not bf.target_symbol
                and matched_clause
                and bf.exception_type
                in {"IndexError", "ZeroDivisionError", "RecursionError"}
            ):
                verdicts[bf.test_name] = ConflictVerdict.PROTECTED_F2P
            elif (
                bf.test_name in over_constrained_tests
                and bf.exception_type == "AssertionError"
            ):
                verdicts[bf.test_name] = ConflictVerdict.DOF_OVERCONSTRAINED
            else:
                verdicts[bf.test_name] = ConflictVerdict.UNKNOWN

        return verdicts

    def run(
        self,
        spec: BlindSpecInput,
        initial_test_code: Optional[str] = None,
        base_failures: Optional[List[BaseFailureTrace]] = None,
    ) -> HarnessResult:
        # 1. Blindfolded Phase (strictly NO test code passed!)
        raw_partition = self.backend.build_blind_epistemic_partition(spec)
        partition = self.kernel.filter_and_certify(spec, raw_partition)

        # 2. Initial Test Suite (either frozen Codex baseline draft or freshly authored)
        current_code = (
            initial_test_code
            if initial_test_code is not None
            else self.backend.author_causal_tests(spec, partition)
        )

        all_witnesses = partition.y_plus_witnesses + partition.y_minus_witnesses
        rollbacks: List[Dict[str, Any]] = []
        protected_f2p: Set[str] = set()
        rounds_run = 0

        causal_findings: List[CausalAuditFinding] = []
        verdicts: List[ClauseVerdict] = []
        base_verdicts: Dict[str, ConflictVerdict] = {}

        for r in range(self.max_rounds):
            rounds_run = r + 1
            causal_findings = self.auditor.audit(spec, partition, current_code)
            verdicts = self.sandbox.evaluate_witnesses(current_code, all_witnesses)

            if base_failures:
                base_verdicts = self.adjudicate_base_conflicts(
                    partition, base_failures, causal_findings, witness_verdicts=verdicts
                )
                for tname, cv in base_verdicts.items():
                    if cv == ConflictVerdict.PROTECTED_F2P:
                        protected_f2p.add(tname)

            flagged_verdicts = [v for v in verdicts if v.flagged_issue is not None]
            actionable_causal = [
                f for f in causal_findings if f.kind != "undefined_raises"
            ]
            dof_base_conflicts = [
                t
                for t, cv in base_verdicts.items()
                if cv
                in {
                    ConflictVerdict.DOF_OVERCONSTRAINED,
                    ConflictVerdict.PRE_TARGET_HYGIENE,
                }
            ]

            if (
                not flagged_verdicts
                and not actionable_causal
                and not dof_base_conflicts
            ):
                break

            killed_y_minus_before = {
                v.witness_id
                for v in verdicts
                if v.witness_kind == "y_minus" and v.assertion_passed is False
            }
            issue_count_before = len(flagged_verdicts) + len(actionable_causal)

            candidate_code = self.backend.refine_tests(
                spec=spec,
                partition=partition,
                current_test_code=current_code,
                causal_findings=actionable_causal,
                flagged_verdicts=flagged_verdicts,
                protected_f2p=sorted(protected_f2p),
                dof_base_conflicts=dof_base_conflicts,
            )

            # Anti-Cheating Rollback Guard (OPAL / CuVerFlo principle)
            rollback_reason = self._check_anti_cheating(
                previous_code=current_code,
                candidate_code=candidate_code,
                protected_f2p=protected_f2p,
                killed_y_minus_before=killed_y_minus_before,
                all_witnesses=all_witnesses,
                spec=spec,
                partition=partition,
                issue_count_before=issue_count_before,
            )
            if rollback_reason:
                rollbacks.append({"round": rounds_run, "reason": rollback_reason})
                break

            current_code = candidate_code

        # Final audit on accepted suite
        causal_findings = self.auditor.audit(spec, partition, current_code)
        verdicts = self.sandbox.evaluate_witnesses(current_code, all_witnesses)

        # Tiered split: quarantine Undefined-Domain tests (never Protected F2P!)
        quarantine_reasons: Dict[str, str] = {}
        for f in causal_findings:
            if f.kind == "undefined_raises" and f.test_name not in protected_f2p:
                quarantine_reasons[f.test_name] = f.detail
        for tname, cv in base_verdicts.items():
            if (
                cv == ConflictVerdict.UNDEFINED_QUARANTINE
                and tname not in protected_f2p
            ):
                quarantine_reasons[tname] = "base_conflict_on_undefined_domain"

        accept_suite, explore_suite = split_tiered_suites(
            current_code,
            set(quarantine_reasons.keys()),
            quarantine_reasons,
        )

        metrics = {
            "certified_must_hold": len(partition.must_hold),
            "certified_y_plus": len(partition.y_plus_witnesses),
            "certified_y_minus": len(partition.y_minus_witnesses),
            "rejected_bogus_witnesses": len(partition.rejected_witnesses),
            "flagged_over_constrained": sum(
                1 for v in verdicts if v.flagged_issue == "over_constrained"
            ),
            "flagged_weak_assertion": sum(
                1 for v in verdicts if v.flagged_issue == "weak_assertion"
            ),
            "quarantined_tests": len(quarantine_reasons),
            "protected_f2p_count": len(protected_f2p),
            "rollback_count": len(rollbacks),
        }

        return HarnessResult(
            task_id=spec.task_id,
            acceptance_suite=accept_suite,
            exploratory_suite=explore_suite,
            partition=partition,
            causal_findings=causal_findings,
            witness_verdicts=verdicts,
            protected_f2p_tests=sorted(protected_f2p),
            rollbacks=rollbacks,
            rounds_run=rounds_run,
            metrics=metrics,
        )

    def _check_anti_cheating(
        self,
        previous_code: str,
        candidate_code: str,
        protected_f2p: Set[str],
        killed_y_minus_before: Set[str],
        all_witnesses: List[Any],
        spec: BlindSpecInput,
        partition: EpistemicPartition,
        issue_count_before: int,
    ) -> Optional[str]:
        try:
            ast.parse(candidate_code)
        except SyntaxError as exc:
            return f"syntax_error:{exc}"

        prev_fps = _extract_test_fingerprints(previous_code)
        new_fps = _extract_test_fingerprints(candidate_code)
        if not new_fps:
            return "empty_test_suite"

        # Guard 1: Cannot delete, skip, or alter the body/helpers of any protected F2P test
        missing_f2p = protected_f2p - set(new_fps.keys())
        if missing_f2p:
            return f"deleted_protected_f2p:{sorted(missing_f2p)}"
        altered_f2p = [
            name
            for name in sorted(protected_f2p)
            if name in prev_fps and new_fps.get(name) != prev_fps[name]
        ]
        if altered_f2p:
            return f"altered_protected_f2p_behavior:{altered_f2p}"

        # Guard 2: Cannot weaken assertions so previously killed y- witnesses survive
        new_verdicts = self.sandbox.evaluate_witnesses(candidate_code, all_witnesses)
        killed_y_minus_after = {
            v.witness_id
            for v in new_verdicts
            if v.witness_kind == "y_minus" and v.assertion_passed is False
        }
        regressed_y_minus = killed_y_minus_before - killed_y_minus_after
        if regressed_y_minus:
            return f"weakened_obligation_y_minus_survived:{sorted(regressed_y_minus)}"

        # Guard 3: Must not increase total flagged issues
        new_causal = [
            f
            for f in self.auditor.audit(spec, partition, candidate_code)
            if f.kind != "undefined_raises"
        ]
        new_flagged = [v for v in new_verdicts if v.flagged_issue is not None]
        if len(new_flagged) + len(new_causal) > issue_count_before:
            return f"issues_increased:{issue_count_before}->{len(new_flagged) + len(new_causal)}"

        return None
