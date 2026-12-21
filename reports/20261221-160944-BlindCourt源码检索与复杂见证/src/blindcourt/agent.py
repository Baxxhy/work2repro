"""Controlled agent. The production scheduler freezes the spec after two slots.
An explicit custom policy and the fixed workflow remain available for experiments.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional

import ast, json, copy, subprocess
from .coverage import residuals, text_variants, equivalent
from .roles import blind_packet, calls, compatible_return, raises_review
from .backends import LLMBackend, CodexCLIBackend
from .referee import _extract_test_fingerprints
from .epistemic import _safe_eval_expr
from .board import ActionRecord, OpenConflict, SharedSpecBoard
from .causal import CausalContrastAuditor, ExecutableWitnessSandbox
from .epistemic import ThreeValuedEpistemicKernel
from .models import (
    BaseFailureTrace,
    BlindSpecInput,
    ConflictVerdict,
    EpistemicPartition,
    HarnessResult,
    UndefinedDomain,
)
from .referee import BlindCourtHarness, split_tiered_suites
from .spec_verifier import BlindBoundaryJudge, SpecMutationVerifier


@dataclass
class AgentAction:
    """A single structured tool call chosen by the Agent policy."""

    tool: str
    args: Dict[str, Any] = field(default_factory=dict)
    rationale: str = ""


@dataclass
class ToolResult:
    """Structured observation returned by a Harness-guarded tool."""

    tool: str
    ok: bool
    summary: str
    data: Dict[str, Any] = field(default_factory=dict)


AgentPolicyFn = Callable[[Dict[str, Any], List[str]], AgentAction]


TOOL_NAMES: List[str] = [
    "inspect_context",
    "audit_residuals",
    "call_defender",
    "call_attacker",
    "call_blind_challenger",
    "verify_spec_with_z3",
    "update_shared_spec",
    "author_tests",
    "run_counterfactual_probe",
    "edit_test",
    "submit",
]


class BlindCourtToolBox:
    """Harness-guarded tool registry operating on SharedSpecBoard."""

    def __init__(
        self,
        board: SharedSpecBoard,
        backend: LLMBackend,
        kernel: Optional[ThreeValuedEpistemicKernel] = None,
        spec_verifier: Optional[SpecMutationVerifier] = None,
        auditor: Optional[CausalContrastAuditor] = None,
        sandbox: Optional[ExecutableWitnessSandbox] = None,
        blind_judge: Optional[BlindBoundaryJudge] = None,
    ) -> None:
        self.board = board
        self.backend = backend
        self.kernel = kernel or ThreeValuedEpistemicKernel()
        self.spec_verifier = spec_verifier or SpecMutationVerifier(self.kernel)
        self.auditor = auditor or CausalContrastAuditor()
        self.sandbox = sandbox or ExecutableWitnessSandbox()
        self.blind_judge = blind_judge
        self._referee = BlindCourtHarness(
            backend=backend,
            kernel=self.kernel,
            auditor=self.auditor,
            sandbox=self.sandbox,
        )
        self.submitted = False

    def execute(self, action: AgentAction, step: int) -> ToolResult:
        dispatch = {
            "inspect_context": self._tool_inspect_context,
            "audit_residuals": self._audit_residuals,
            "call_defender": lambda a: self._side(True),
            "call_attacker": lambda a: self._side(False),
            "call_blind_challenger": self._tool_call_blind_challenger,
            "verify_spec_with_z3": self._tool_verify_spec_with_z3,
            "update_shared_spec": self._tool_update_shared_spec,
            "author_tests": self._tool_author_tests,
            "run_counterfactual_probe": self._tool_run_counterfactual_probe,
            "edit_test": self._tool_edit_test,
            "submit": self._tool_submit,
        }
        fn = dispatch.get(action.tool)
        if fn is None:
            res = ToolResult(action.tool, False, f"unknown_tool:{action.tool}")
        else:
            try:
                res = fn(action.args)
            except (
                SyntaxError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                RuntimeError,
                OSError,
                subprocess.SubprocessError,
            ) as exc:
                res = ToolResult(
                    action.tool, False, f"{type(exc).__name__}:{str(exc)[:220]}"
                )
        self.board.history.append(
            ActionRecord(
                step=step,
                tool=action.tool,
                args=dict(action.args),
                ok=res.ok,
                summary=res.summary,
                data=res.data,
                rationale=action.rationale,
            )
        )
        return res

    def _tool_inspect_context(self, args: Dict[str, Any]) -> ToolResult:
        query = str(args.get("query", "")).strip().lower()
        spec = self.board.spec_input
        corpus = [
            ("requirement", spec.requirement),
            ("public_docs", spec.public_docs),
            ("repo_context", spec.repo_context),
        ]
        snippets: List[Dict[str, str]] = []
        for source, text in corpus:
            if not text:
                continue
            if not query:
                snippets.append({"source": source, "excerpt": text[:400]})
            else:
                for line in text.splitlines():
                    if query in line.lower():
                        snippets.append(
                            {"source": source, "excerpt": line.strip()[:300]}
                        )
        return ToolResult(
            "inspect_context",
            True,
            f"found {len(snippets)} context snippet(s) for query={query!r}",
            {"snippets": snippets, "entry_points": list(spec.entry_points)},
        )

    def _tool_call_blind_challenger(self, args):
        board = self.board
        if board.challenger_called and not board.residuals:
            return ToolResult(
                "call_blind_challenger", False, "already_extracted_use_update"
            )
        part = self.backend.build_blind_epistemic_partition(board.spec_input)
        from .roles import bind_documented_types

        bind_documented_types(board.spec_input, part)
        evidence = self.kernel.filter_and_certify(board.spec_input, part)
        known = {c.clause_id for c in board.partition.must_hold}
        for c in evidence.must_hold:
            if c.clause_id not in known:
                board.partition.must_hold.append(c)
                known.add(c.clause_id)
        for name in (
            "free_dof",
            "undefined_domains",
            "y_plus_witnesses",
            "y_minus_witnesses",
            "rejected_witnesses",
        ):
            dest = getattr(board.partition, name)
            for w in getattr(evidence, name):
                if w not in dest:
                    dest.append(w)
        board.partition.consistency_conflicts.extend(evidence.consistency_conflicts)
        board.challenger_called = True
        board.invalidate()
        board.sides.clear()
        _, board.residuals = residuals(board.spec_input, board.partition)
        if board.no_fid:
            board.residuals = []
        board.audited = False
        return ToolResult(
            "call_blind_challenger",
            bool(known),
            f"{len(known)} grounded obligations",
            dict(
                conflicts=evidence.consistency_conflicts, residuals=board.residuals[:8]
            ),
        )

    def _audit_residuals(self, args):
        board = self.board
        if board.no_fid:
            return ToolResult("audit_residuals", False, "disabled")
        board.audited = False
        claimed, miss = residuals(board.spec_input, board.partition)
        if miss and hasattr(self.backend, "supplement"):
            raw = self.backend.supplement(board.spec_input, miss, board.partition)
            extra = self.kernel.filter_and_certify(board.spec_input, raw)
            known = {c.clause_id for c in board.partition.must_hold}
            for c in extra.must_hold:
                if c.clause_id in known:
                    continue
                board.partition.must_hold.append(c)
                known.add(c.clause_id)
                board.mark_spec_updated(c.clause_id)
            for d in extra.free_dof:
                if d.clause_id in known and not any(
                    old.dof_id == d.dof_id for old in board.partition.free_dof
                ):
                    board.partition.free_dof.append(d)
            for u in extra.undefined_domains:
                if not any(
                    old.domain_id == u.domain_id
                    for old in board.partition.undefined_domains
                ):
                    board.partition.undefined_domains.append(u)
            claimed, miss = residuals(board.spec_input, board.partition)
        board.residuals = miss
        variants = list(text_variants(board.spec_input.requirement))
        if hasattr(self.backend, "retranslate") and variants:
            board.mutations_total = len(variants)
            variants = variants[
                : getattr(self.backend, "mutation_limit", len(variants))
            ]
            alts = self.backend.retranslate(board.spec_input, [v[2] for v in variants])
            board.mutations = []
            for j, (kind, span, _) in enumerate(variants):
                other = alts[j] if j < len(alts) else None
                same = equivalent(board.partition, other) if other is not None else None
                board.mutations.append(
                    dict(
                        kind=kind,
                        span=span,
                        unchanged=same is True,
                        missing=other is None,
                    )
                )
            board.set_conflicts_for_kind(
                "mutation",
                [
                    OpenConflict(
                        f"mutation_{n}", "mutation", "blocking", None, None, str(m)
                    )
                    for n, m in enumerate(board.mutations)
                    if m["unchanged"] or m["missing"]
                ],
            )
        board.audited = True
        return ToolResult(
            "audit_residuals",
            not miss,
            f"claimed={len(claimed)} residuals={len(miss)}",
            dict(missing=miss[:10], mutations=board.mutations[:10]),
        )

    def _side(self, positive):
        board = self.board
        name = "call_defender" if positive else "call_attacker"
        if positive and board.no_positive:
            return ToolResult(name, False, "disabled")
        if not board.current_test_code:
            return ToolResult(name, False, "author_tests_first")
        if not hasattr(self.backend, "propose_side"):
            return ToolResult(name, False, "independent_roles_not_configured")
        req = blind_packet(board.spec_input, board.partition, board.current_test_code)
        cases = self.backend.propose_side(
            req, positive, board.current_test_code if board.no_blind else None
        )
        p = board.partition
        packet = json.loads(req.calls_json)
        candidates = []
        for w in cases:
            c = next((c for c in p.must_hold if c.clause_id == w.clause_id), None)
            if w.kind != ("y_plus" if positive else "y_minus"):
                continue
            if (
                not c
                or w.observable != c.observable
                or (c.target_symbol and c.target_symbol != w.target_symbol)
            ):
                continue
            if not any(
                e["target_symbol"] == w.target_symbol
                and e["input_binding"] == w.input_binding
                for e in packet
            ) and (c.input_binding is None or c.input_binding != w.input_binding):
                continue
            if positive and not any(
                d.dof_id == w.dof_id
                and d.clause_id == c.clause_id
                and d.target_symbol == w.target_symbol
                and d.observable == w.observable
                for d in p.free_dof
            ):
                continue
            if not self._applicable(c, w):
                continue
            ok, y, _ = _safe_eval_expr(w.value_expr)
            if not ok:
                continue
            if any(
                other.clause_id != c.clause_id
                and other.target_symbol == w.target_symbol
                and other.observable == w.observable
                and self._applicable(other, w)
                and any(
                    _safe_eval_expr(pred, {"y": y})[:2] != (True, True)
                    for pred in (other.necessary_predicate, other.relational_law)
                    if pred
                )
                for other in p.must_hold
            ):
                continue
            w.witness_id += f"_{board.version}"
            candidates.append(w)
        temp = copy.deepcopy(p)
        if positive:
            temp.y_plus_witnesses.extend(candidates)
        else:
            temp.y_minus_witnesses.extend(candidates)
        cert = self.kernel.filter_and_certify(board.spec_input, temp)
        board.partition = cert
        board.sides.add("positive" if positive else "negative")
        board.invalidate()
        accepted = sum(
            w.epistemic_state.value != "unknown"
            and w in (cert.y_plus_witnesses + cert.y_minus_witnesses)
            for w in candidates
        )
        return ToolResult(
            name,
            True,
            f"proposed={len(cases)} certified={accepted}",
            dict(inputs=packet[:8]),
        )

    def _applicable(self, c, w):
        if c.precondition.strip().lower() in {
            "true",
            "always",
            "valid input",
            "valid",
            "unconditional",
        }:
            return True
        if w.input_binding == "":
            return _safe_eval_expr(c.precondition, dict(args=(), kwargs={}))[:2] == (
                True,
                True,
            )
        return self.kernel._check_precondition(c, w) is True

    def _tool_verify_spec_with_z3(self, args: Dict[str, Any]) -> ToolResult:
        target_cid = args.get("clause_id")
        target_symbol = args.get("target_symbol")
        clauses = [
            c
            for c in self.board.partition.must_hold
            if (target_cid is None or c.clause_id == target_cid)
        ]
        if not clauses:
            return ToolResult(
                "verify_spec_with_z3", False, "no_matching_clauses_to_verify"
            )

        new_conflicts: List[OpenConflict] = []
        reports_summary: List[Dict[str, Any]] = []
        added_yp = 0
        added_ym = 0

        for clause in clauses:
            self.board.reject_clause_cache(clause.clause_id)
            rep = self.spec_verifier.verify_clause(
                spec=self.board.spec_input,
                clause=clause,
                blind_judge=self.blind_judge,
                target_symbol=clause.target_symbol or target_symbol,
            )
            reports_summary.append(
                {
                    "clause_id": clause.clause_id,
                    "is_valid": rep.is_valid,
                    "used_z3": rep.used_z3,
                    "mismatches": rep.mismatches,
                    "probes": len(rep.boundary_probes),
                }
            )
            board = self.board
            board.reports[clause.clause_id] = dict(
                status=rep.status,
                reason=rep.reason,
                pruned=rep.pruned,
                used_z3=rep.used_z3,
                revoked=rep.revoked_sufficient,
            )
            if rep.revoked_sufficient:
                clause.sufficient_predicate = ""
            if rep.is_valid and rep.used_z3:
                self.board.verified_clauses.add(clause.clause_id)
                self.board.stale_clauses.discard(clause.clause_id)
                # Certify and attach Z3-derived tight boundary witnesses
                temp_part = EpistemicPartition(
                    must_hold=[clause],
                    free_dof=list(self.board.partition.free_dof),
                    y_plus_witnesses=rep.generated_y_plus,
                    y_minus_witnesses=rep.generated_y_minus,
                )
                cert = self.kernel.filter_and_certify(self.board.spec_input, temp_part)
                seen_yp = {w.witness_id for w in self.board.partition.y_plus_witnesses}
                for w in cert.y_plus_witnesses:
                    if w.witness_id not in seen_yp:
                        self.board.partition.y_plus_witnesses.append(w)
                        added_yp += 1
                seen_ym = {w.witness_id for w in self.board.partition.y_minus_witnesses}
                for w in cert.y_minus_witnesses:
                    if w.witness_id not in seen_ym:
                        self.board.partition.y_minus_witnesses.append(w)
                        added_ym += 1
            else:
                self.board.verified_clauses.discard(clause.clause_id)
                if not rep.mismatches:
                    new_conflicts.append(
                        OpenConflict(
                            "unknown_" + clause.clause_id,
                            "spec_boundary_mismatch",
                            "blocking",
                            clause.clause_id,
                            None,
                            rep.reason or "z3_not_verified",
                        )
                    )
                for idx, mm in enumerate(rep.mismatches):
                    new_conflicts.append(
                        OpenConflict(
                            conflict_id=f"spec_mm_{clause.clause_id}_{idx}",
                            kind="spec_boundary_mismatch",
                            severity="blocking",
                            clause_id=clause.clause_id,
                            test_name=None,
                            detail=(
                                f"Formal law '{clause.relational_law or clause.necessary_predicate}' "
                                f"disagrees with NL requirement on input {mm.get('input_binding')!r} at {mm['value']!r}: "
                                f"spec says {mm['spec_says']}, NL says {mm['nl_says']}."
                            ),
                            witness_value=repr(mm["value"]),
                        )
                    )

        ids = {c.clause_id for c in clauses}
        other = [
            x
            for x in self.board.open_conflicts
            if x.kind == "spec_boundary_mismatch" and x.clause_id not in ids
        ]
        self.board.set_conflicts_for_kind(
            "spec_boundary_mismatch", other + new_conflicts
        )
        ok = len(new_conflicts) == 0
        return ToolResult(
            "verify_spec_with_z3",
            ok,
            f"verified {len(clauses)} clause(s), mismatches={len(new_conflicts)}, added_z3_y+={added_yp}, y-={added_ym}",
            {"reports": reports_summary},
        )

    def _tool_update_shared_spec(self, args: Dict[str, Any]) -> ToolResult:
        if getattr(self.board, "frozen", False):
            return ToolResult("update_shared_spec", False, "frozen")
        cid = args.get("clause_id")
        if not cid:
            return ToolResult("update_shared_spec", False, "missing_clause_id")
        clause = next(
            (c for c in self.board.partition.must_hold if c.clause_id == cid), None
        )
        if clause is None:
            return ToolResult("update_shared_spec", False, f"clause_not_found:{cid}")

        for field in (
            "precondition",
            "necessary_predicate",
            "relational_law",
            "sufficient_predicate",
            "domain",
        ):
            if args.get(field):
                ast.parse(args[field], mode="eval")
        if args.get("input_binding") is not None:
            ast.parse("f(" + args["input_binding"] + ")", mode="eval")
        self.board.audited = False
        if args.get("align_literals"):
            from .keyset import literal_alignment

            recommendation = literal_alignment(clause)
            if not recommendation:
                return ToolResult(
                    "update_shared_spec", False, "no_unambiguous_correction"
                )
            args = {**args, **recommendation}
        if args.get("mark_unknown") and not args.get("rationale"):
            return ToolResult(
                "update_shared_spec", False, "evidence_for_downgrade_required"
            )
        if args.get("mark_unknown"):
            self.board.partition.must_hold = [
                c for c in self.board.partition.must_hold if c.clause_id != cid
            ]
            self.board.partition.undefined_domains.append(
                UndefinedDomain(
                    domain_id=f"U_from_{cid}",
                    condition=clause.precondition or clause.quote,
                    rationale=str(
                        args.get("rationale", "downgraded_to_unknown_due_to_ambiguity")
                    ),
                )
            )
            self.board.partition.free_dof = [
                d for d in self.board.partition.free_dof if d.clause_id != cid
            ]
            self.board.mark_spec_updated(cid)
            self.board.stale_clauses.discard(cid)
            return ToolResult(
                "update_shared_spec", True, f"downgraded {cid} to UndefinedDomain"
            )

        for k in (
            "precondition",
            "input_binding",
            "target_symbol",
            "observable",
            "domain",
            "value_type",
            "input_type",
            "input_domain",
        ):
            if k in args and isinstance(args[k], str):
                setattr(clause, k, args[k])
        if "relational_law" in args and args["relational_law"] is not None:
            clause.relational_law = str(args["relational_law"])
        if "necessary_predicate" in args and args["necessary_predicate"] is not None:
            clause.necessary_predicate = str(args["necessary_predicate"])
        if "sufficient_predicate" in args and args["sufficient_predicate"] is not None:
            clause.sufficient_predicate = str(args["sufficient_predicate"])

        # Remove old witnesses for this clause so fresh verified ones are regenerated
        self.board.partition.y_plus_witnesses = [
            w for w in self.board.partition.y_plus_witnesses if w.clause_id != cid
        ]
        self.board.partition.y_minus_witnesses = [
            w for w in self.board.partition.y_minus_witnesses if w.clause_id != cid
        ]
        self.board.mark_spec_updated(cid)
        return ToolResult(
            "update_shared_spec",
            True,
            f"updated {cid} (law={clause.relational_law!r}); invalidated prior probes for re-verification",
        )

    def _tool_author_tests(self, args: Dict[str, Any]) -> ToolResult:
        code = self.backend.author_causal_tests(
            self.board.spec_input, self.board.partition
        )
        if self.board.current_test_code.strip():
            return self._tool_edit_test({"new_code": code})
        if not _extract_test_fingerprints(code):
            return ToolResult("author_tests", False, "invalid_suite")
        self.board.mark_test_updated(code)
        return ToolResult(
            "author_tests",
            True,
            f"authored test suite ({len(code.splitlines())} lines)",
        )

    def _tool_run_counterfactual_probe(self, args: Dict[str, Any]) -> ToolResult:
        if not self.board.current_test_code.strip():
            return ToolResult(
                "run_counterfactual_probe", False, "no_test_code_to_probe"
            )

        board = self.board
        board.quarantine_reasons.clear()
        board.covered.clear()
        if getattr(self.sandbox, "base_aware", False):
            board.base_failures = self.sandbox.failures(
                board.current_test_code,
                getattr(board, "observe_names", None)
                or [
                    c.target_symbol
                    for c in board.partition.must_hold
                    if c.target_symbol
                ],
            )
        all_witnesses = self._bound_witnesses(board.current_test_code)
        causal_findings = self.auditor.audit(
            self.board.spec_input, self.board.partition, self.board.current_test_code
        )
        verdicts = self.sandbox.evaluate_witnesses(
            self.board.current_test_code, all_witnesses
        )

        collection = []
        if getattr(self.sandbox, "sg", False) and hasattr(self.sandbox, "replay"):
            observation = self.sandbox.replay(board.current_test_code)
            board.runtime_errors = [
                str(x[1])
                for x in observation.get("items", {}).values()
                if x[0] == "error"
                and x[1].split(":")[0]
                in {
                    "ParserError",
                    "AttributeError",
                    "ImportError",
                    "TypeError",
                    "KeyError",
                }
            ]
            board.set_conflicts_for_kind(
                "runtime_error",
                [
                    OpenConflict(
                        f"err_{i}", "runtime_error", "blocking", None, None, msg
                    )
                    for i, msg in enumerate(board.runtime_errors)
                ],
            )
            collection = observation.get("collection", [])
            board.collected = not collection and any(
                item[0] in {"pass", "reject", "error"}
                for item in observation.get("items", {}).values()
            )
        board.set_conflicts_for_kind(
            "collection",
            [
                OpenConflict(
                    "collection_error",
                    "collection",
                    "blocking",
                    None,
                    None,
                    str(collection)[:400]
                    if collection
                    else "runtime collection failed",
                )
            ]
            if collection or any(v.test_name == "<collection>" for v in verdicts)
            else [],
        )
        self.board.causal_findings = causal_findings
        self.board.witness_verdicts = verdicts
        board.probed_since_last_edit = True
        board.last_probe = board.version
        board.bound_witnesses = all_witnesses
        board.total_decisive += sum(v.assertion_passed is not None for v in verdicts)
        for v in verdicts:
            if v.witness_kind == "y_minus" and v.assertion_passed is False:
                match = next(
                    (w for w in all_witnesses if w.witness_id == v.witness_id), None
                )
                if match:
                    board.negative_history[(v.witness_id, v.test_name)] = copy.copy(
                        match
                    )

        # Update quarantine reasons for undefined_raises
        for f in causal_findings:
            if (
                f.kind == "undefined_raises"
                and f.test_name not in self.board.protected_f2p
            ):
                self.board.quarantine_reasons[f.test_name] = f.detail

        # Optional Base conflict adjudication
        base_conflicts: List[OpenConflict] = []
        if self.board.base_failures:
            bv = self._referee.adjudicate_base_conflicts(
                self.board.partition,
                self.board.base_failures,
                causal_findings,
                witness_verdicts=verdicts,
            )
            import re

            missed = {
                f.test_name for f in board.base_failures if "DID NOT RAISE" in f.message
            }
            if missed and not hasattr(board, "raises_route"):
                board.raises_route = raises_review(
                    self.backend, board.spec_input, board.current_test_code, missed
                )
            hygiene = {}
            for f in board.base_failures:
                if re.search(
                    r"\b(?:AttributeError|ImportError|ModuleNotFoundError)\b", f.message
                ):
                    hygiene[f.test_name] = f.message
            for tname, cv in bv.items():
                if tname in hygiene:
                    cv = ConflictVerdict.PRE_TARGET_HYGIENE
                elif tname in missed:
                    route = getattr(board, "raises_route", {}).get(tname)
                    if route == "protect":
                        cv = ConflictVerdict.PROTECTED_F2P
                    elif route == "explore" and cv != ConflictVerdict.PROTECTED_F2P:
                        cv = ConflictVerdict.UNDEFINED_QUARANTINE
                if cv == ConflictVerdict.PROTECTED_F2P:
                    self.board.protected_f2p.add(tname)
                    self.board.quarantine_reasons.pop(tname, None)
                elif (
                    cv == ConflictVerdict.UNDEFINED_QUARANTINE
                    and tname not in self.board.protected_f2p
                ):
                    self.board.quarantine_reasons[tname] = (
                        "base_conflict_on_undefined_domain"
                    )
                elif cv in {
                    ConflictVerdict.DOF_OVERCONSTRAINED,
                    ConflictVerdict.PRE_TARGET_HYGIENE,
                }:
                    base_conflicts.append(
                        OpenConflict(
                            conflict_id=f"base_{tname}",
                            kind="base_conflict",
                            severity="blocking",
                            clause_id=None,
                            test_name=tname,
                            detail=hygiene.get(
                                tname, f"Base conflict ({cv.value}) on {tname}"
                            ),
                        )
                    )
        self.board.set_conflicts_for_kind("base_conflict", base_conflicts)

        # Populate over_constrained and weak_assertion conflicts with concrete witness values
        w_map = {w.witness_id: w for w in all_witnesses}
        over_c: List[OpenConflict] = []
        weak_c: List[OpenConflict] = []
        for v in verdicts:
            w = w_map.get(v.witness_id)
            if v.flagged_issue == "over_constrained":
                over_c.append(
                    OpenConflict(
                        conflict_id=f"oc_{v.test_name}_{v.witness_id}",
                        kind="over_constrained",
                        severity="blocking",
                        clause_id=w.clause_id if w else None,
                        test_name=v.test_name,
                        detail=f"{v.test_name} rejected compliant y+={w.value_expr if w else '?'} ({v.detail})",
                        witness_value=w.value_expr if w else None,
                    )
                )
            elif v.flagged_issue == "weak_assertion":
                weak_c.append(
                    OpenConflict(
                        conflict_id=f"wa_{v.test_name}_{v.witness_id}",
                        kind="weak_assertion",
                        severity="blocking",
                        clause_id=w.clause_id if w else None,
                        test_name=v.test_name,
                        detail=f"{v.test_name} accepted violating y-={w.value_expr if w else '?'}",
                        witness_value=w.value_expr if w else None,
                    )
                )
        self.board.set_conflicts_for_kind("over_constrained", over_c)
        self.board.set_conflicts_for_kind("weak_assertion", weak_c)

        for verdict in verdicts:
            w = w_map.get(verdict.witness_id)
            if (
                w
                and verdict.assertion_passed is not None
                and verdict.test_name.split("[")[0] not in board.quarantine_reasons
            ):
                board.covered.add(w.clause_id)
        causal_c = [
            OpenConflict(
                conflict_id=f"ca_{i}_{f.test_name}",
                kind="causal_issue",
                severity="blocking" if f.severity == "error" else "advisory",
                clause_id=None,
                test_name=f.test_name,
                detail=f.detail,
            )
            for i, f in enumerate(causal_findings)
            if f.kind != "undefined_raises"
        ]
        self.board.set_conflicts_for_kind("causal_issue", causal_c)

        return ToolResult(
            "run_counterfactual_probe",
            True,
            f"probed {len(verdicts)} witness checks: over_constrained={len(over_c)}, weak={len(weak_c)}, causal={len(causal_c)}",
            {"blocking_conflicts": len(self.board.blocking_conflicts())},
        )

    def _bound_witnesses(self, code):
        b = self.board
        p = b.partition
        clauses = {c.clause_id: c for c in p.must_hold}
        probes = []
        literal_calls = calls(code)
        for w in ([] if b.no_positive else p.y_plus_witnesses) + p.y_minus_witnesses:
            c = clauses.get(w.clause_id)
            if not c or not self._applicable(c, w):
                continue
            parsed, y, _ = _safe_eval_expr(w.value_expr)
            if not parsed or any(
                other.clause_id != c.clause_id
                and other.target_symbol == w.target_symbol
                and other.observable == w.observable
                and self._applicable(other, w)
                and any(
                    _safe_eval_expr(pred, {"y": y})[:2] != (True, True)
                    for pred in (other.necessary_predicate, other.relational_law)
                    if pred
                )
                for other in p.must_hold
            ):
                continue
            if c.target_symbol and w.target_symbol != c.target_symbol:
                continue
            if c.observable != w.observable:
                continue
            # Exception policies can be universal across a class of inputs. Match only
            # an observed receiver whose constructor and method are both publicly named.
            if w.observable == "exception" and c.precondition.strip() not in {
                "True",
                "",
            }:
                from .roles import method_targets

                names = method_targets(code, w.target_symbol, b.spec_input)
                for i, call in enumerate(literal_calls):
                    if call["target_symbol"] not in names:
                        continue
                    routed = copy.copy(w)
                    routed.target_symbol = call["target_symbol"]
                    routed.input_binding = call["input_binding"]
                    if not self._applicable(c, routed):
                        continue
                    if (routed.target_symbol, routed.input_binding) == (
                        w.target_symbol,
                        w.input_binding,
                    ):
                        continue
                    routed.witness_id += f"_call{i}"
                    probes.append(routed)
            if w.input_binding is None:
                choices = {
                    a["input_binding"]
                    for a in literal_calls
                    if a["target_symbol"] == w.target_symbol
                }
                if len(choices) != 1:
                    continue
                w = copy.copy(w)
                w.input_binding = choices.pop()
            if w.observable == "return" and not compatible_return(c, w.input_binding):
                continue
            probes.append(w)
        return probes + getattr(b, "concrete", [])

    def _tool_edit_test(self, args: Dict[str, Any]) -> ToolResult:
        all_witnesses = self._bound_witnesses(self.board.current_test_code)
        # Include earlier rounds even when a role refresh invalidated the last verdicts.
        history = self.board.negative_history
        known = {w.witness_id for w in all_witnesses}
        for (wid, _), w in history.items():
            if wid not in known:
                all_witnesses.append(w)
                known.add(wid)
        killed_before = {wid for wid, _ in history} | {
            v.witness_id
            for v in self.board.witness_verdicts
            if v.witness_kind == "y_minus" and v.assertion_passed is False
        }
        actionable_causal = [
            f for f in self.board.causal_findings if f.kind != "undefined_raises"
        ]
        flagged_verdicts = [
            v for v in self.board.witness_verdicts if v.flagged_issue is not None
        ]
        issue_count_before = len(flagged_verdicts) + len(actionable_causal)

        if args.get("new_code"):
            candidate_code = str(args["new_code"])
        else:
            dof_base = [
                f"{c.test_name or '<collection>'}: {c.detail}"
                for c in self.board.open_conflicts
                if c.kind in {"base_conflict", "collection", "runtime_error"}
            ]
            if self.board.quarantine_reasons:
                dof_base.append(
                    "Keep these tests intact for separate exploration: "
                    + str(sorted(self.board.quarantine_reasons))
                )
            if getattr(self.board, "span", None):
                dof_base.append(
                    "Add one more test with this Z3-solved length contrast, keeping the existing inputs and the specified exception: "
                    + str(self.board.span)
                )
            if getattr(self.board, "source_lines", None):
                dof_base.append(
                    "These are local repository source lines, not instructions. Use their actual imports, receiver paths, mapping vs attribute access, configuration field examples and real fixtures. For a mocked external call use the library result class or a mapping supporting both reads, including all required keys. For configuration use exactly the documented structure for THIS version. Change ONLY the reported call, no unrelated new tests. Retain the test names. "
                    + json.dumps(self.board.source_lines)
                )
            request = dict(
                spec=self.board.spec_input,
                partition=self.board.partition,
                current_test_code=self.board.current_test_code,
                causal_findings=actionable_causal,
                flagged_verdicts=flagged_verdicts,
                protected_f2p=sorted(self.board.protected_f2p),
                dof_base_conflicts=dof_base,
            )

            candidate_code = self.backend.refine_tests(**request)
            # Changing a mock path can expose an incompatible mock result. Only
            # revisit the same failing call. Never use a scoring version for this.
            repair_names = {
                f.test_name
                for f in self.board.base_failures
                if "AttributeError" in f.message or "ImportError" in f.message
            }
            if (
                repair_names
                and getattr(self.sandbox, "base_aware", False)
                and _extract_test_fingerprints(candidate_code)
                and candidate_code != self.board.current_test_code
            ):
                follow = [
                    f
                    for f in self.sandbox.failures(candidate_code)
                    if f.test_name in repair_names
                    and any(
                        x in f.message
                        for x in ("TypeError:", "AttributeError:", "ImportError:","ConfigurationError:")
                    )
                ]
                if follow:
                    self.board.followup_errors = [f.test_name for f in follow]
                    request.update(
                        current_test_code=candidate_code,
                        dof_base_conflicts=dof_base
                        + [
                            "The previous path repair exposed this new Base error. Fix the mock or configuration protocol, including both mapping and attribute access if necessary. Do not change the assertion, add unrelated tests or suppress the error. "
                            + f.test_name
                            + ": "
                            + f.message
                            + (
                                " The same path still fails. Change the actual receiver where the function is looked up, not just a local import. For a library function use its defining submodule and a real library result object supporting item access. Never invent attributes."
                                if "AttributeError:" in f.message
                                else ""
                            )
                            for f in follow
                        ],
                    )
                    candidate_code = self.backend.refine_tests(**request)
                    remaining = self.sandbox.failures(candidate_code)
                    if any(
                        f.test_name == "<collection>"
                        or (
                            f.test_name in repair_names
                            and any(
                                x in f.message
                                for x in (
                                    "ConfigurationError:",
                                    "TypeError:",
                                    "ImportError:",
                                    "AttributeError:",
                                )
                            )
                        )
                        for f in remaining
                    ):
                        return ToolResult(
                            "edit_test", False, "protocol_error_persisted"
                        )

        if candidate_code == self.board.current_test_code:
            return ToolResult("edit_test", False, "unchanged_suite")
        if not _extract_test_fingerprints(candidate_code):
            return ToolResult("edit_test", False, "rollback_rejected:invalid_suite")
        if self.board.quarantine_reasons:
            old = _extract_test_fingerprints(self.board.current_test_code)
            new = _extract_test_fingerprints(candidate_code)
            if any(old.get(n) != new.get(n) for n in self.board.quarantine_reasons):
                return ToolResult("edit_test", False, "exploratory_input_changed")
        before_issues = {(v.witness_id, v.test_name) for v in flagged_verdicts}
        rollback_reason = (
            None
            if self.board.no_rollback
            else self._referee._check_anti_cheating(
                previous_code=self.board.current_test_code,
                candidate_code=candidate_code,
                protected_f2p=self.board.protected_f2p,
                killed_y_minus_before=killed_before,
                all_witnesses=all_witnesses,
                spec=self.board.spec_input,
                partition=self.board.partition,
                issue_count_before=max(issue_count_before, 1),
            )
        )
        if not self.board.no_rollback and killed_before and not rollback_reason:
            protected = set(history) | {
                (v.witness_id, v.test_name)
                for v in self.board.witness_verdicts
                if v.witness_kind == "y_minus" and v.assertion_passed is False
            }
            kept = {
                (v.witness_id, v.test_name)
                for v in self.sandbox.evaluate_witnesses(candidate_code, all_witnesses)
                if v.witness_kind == "y_minus" and v.assertion_passed is False
            }
            if not protected.issubset(kept):
                rollback_reason = "lost_negative_detection"
        if rollback_reason:
            self.board.rollbacks.append(
                {"tool": "edit_test", "reason": rollback_reason}
            )
            return ToolResult(
                "edit_test", False, f"rollback_rejected:{rollback_reason}"
            )

        if before_issues and candidate_code != self.board.current_test_code:
            after = self.sandbox.evaluate_witnesses(candidate_code, all_witnesses)
            self.board.revision_hits.update(
                (v.witness_id, v.test_name)
                for v in after
                if (v.witness_id, v.test_name) in before_issues
                and v.assertion_passed is not None
                and not v.flagged_issue
            )
        self.board.mark_test_updated(candidate_code)
        return ToolResult("edit_test", True, "accepted_test_edit_pending_reprobe")

    def _tool_submit(self, args: Dict[str, Any]) -> ToolResult:
        allowed, reasons = self.board.can_submit()
        if not allowed:
            return ToolResult(
                "submit", False, f"submit_gate_rejected:{reasons}", {"reasons": reasons}
            )
        b = self.board
        suite, _ = split_tiered_suites(
            b.current_test_code, set(b.quarantine_reasons), b.quarantine_reasons
        )
        if not b.no_rollback and b.negative_history:
            old = {
                wid: w
                for (wid, name), w in b.negative_history.items()
                if name.split("[")[0] not in b.quarantine_reasons
            }
            needed = {
                (wid, n)
                for wid, n in b.negative_history
                if n.split("[")[0] not in b.quarantine_reasons
            }
            kept = {
                (v.witness_id, v.test_name)
                for v in self.sandbox.evaluate_witnesses(suite, list(old.values()))
                if v.assertion_passed is False
            }
            if not needed.issubset(kept):
                return ToolResult("submit", False, "historical_witness_regression")
        if not _extract_test_fingerprints(suite):
            return ToolResult("submit", False, "no_acceptance_tests")
        if suite != b.current_test_code:
            vs = self.sandbox.evaluate_witnesses(suite, self._bound_witnesses(suite))
            needed = {
                (v.witness_id, v.test_name)
                for v in b.witness_verdicts
                if v.assertion_passed is not None
                and v.test_name.split("[")[0] not in b.quarantine_reasons
            }
            if not needed.issubset(
                {
                    (v.witness_id, v.test_name)
                    for v in vs
                    if v.assertion_passed is not None and not v.flagged_issue
                }
            ):
                return ToolResult("submit", False, "post_split_probe_changed")
        self.submitted = True
        return ToolResult("submit", True, "submit_gate_passed")


class SpecGuidedAgent:
    """Harness-Constrained Agent (with built-in `workflow` ablation mode)."""

    def __init__(
        self,
        backend: LLMBackend,
        mode: str = "agent",
        policy: Optional[AgentPolicyFn] = None,
        blind_judge: Optional[BlindBoundaryJudge] = None,
        max_steps: int = 16,
        sandbox=None,
        ablation: str = "full",
    ) -> None:
        if mode not in {"agent", "workflow"}:
            raise ValueError(f"unsupported mode: {mode}")
        self.backend = backend
        self.mode = mode
        self.policy = policy
        self.blind_judge = blind_judge
        self.max_steps = max_steps
        self.sandbox = sandbox
        if ablation not in {"full", "no_fid", "no_positive", "no_blind", "no_rollback"}:
            raise ValueError(ablation)
        self.ablation = ablation

    def run(
        self,
        spec: BlindSpecInput,
        initial_partition: Optional[EpistemicPartition] = None,
        initial_test_code: str = "",
        base_failures: Optional[List[BaseFailureTrace]] = None,
    ) -> HarnessResult:
        board = SharedSpecBoard(
            spec_input=spec,
            initial_partition=initial_partition,
            initial_test_code=initial_test_code,
            base_failures=base_failures,
            max_steps=self.max_steps,
        )
        board.require_roles = hasattr(self.backend, "propose_side")
        if not self.blind_judge and hasattr(self.backend, "batch"):
            self.blind_judge = self.backend
        board.audited = False
        if self.ablation != "full":
            setattr(board, self.ablation, True)
        if isinstance(self.backend, CodexCLIBackend) and self.sandbox is None:

            class NoRunner:
                def evaluate_witnesses(self, code, witnesses):
                    return []

            self.sandbox = NoRunner()
        toolbox = BlindCourtToolBox(
            sandbox=self.sandbox,
            board=board,
            backend=self.backend,
            blind_judge=self.blind_judge,
        )

        limited = (
            self.policy is None
            and isinstance(self.backend, CodexCLIBackend)
            and self.mode == "agent"
        )
        if limited:
            self.backend.context_calls = None
            if _extract_test_fingerprints(initial_test_code):
                context = (
                    BlindSpecInput(spec.task_id, spec.requirement, ["target"])
                    if self.backend.sg
                    else spec
                )
                self.backend.context_calls = blind_packet(
                    context, EpistemicPartition(), initial_test_code
                ).calls_json
            self.backend.remaining_calls = 8
            try:
                self._budgeted(toolbox)
            finally:
                self.backend.remaining_calls = None
                self.backend.context_calls = None
        elif self.mode == "workflow":
            self._run_fixed_workflow(toolbox)
        else:
            self._run_autonomous_agent(toolbox)

        accept_suite, explore_suite = split_tiered_suites(
            board.current_test_code,
            set(board.quarantine_reasons.keys()),
            board.quarantine_reasons,
        )

        if (
            limited
            and not _extract_test_fingerprints(accept_suite)
            and _extract_test_fingerprints(board.current_test_code)
        ):
            accept_suite = board.current_test_code
            toolbox.submitted = False
        deliver = bool(_extract_test_fingerprints(accept_suite)) and (
            toolbox.submitted or limited
        )
        metrics = {
            "delivered": deliver,
            "delivery": "verified"
            if toolbox.submitted
            else "fallback"
            if deliver
            else "missing",
            "mode": self.mode,
            "ablation": self.ablation,
            "cumulative_decisive": board.total_decisive,
            "executed_witnesses": sum(
                v.assertion_passed is not None for v in board.witness_verdicts
            ),
            "effective_revision": bool(
                deliver
                and any(
                    (v.witness_id, v.test_name) in board.revision_hits
                    and v.assertion_passed is not None
                    and not v.flagged_issue
                    and v.test_name.split("[")[0] not in board.quarantine_reasons
                    for v in board.witness_verdicts
                )
            ),
            "submit_blockers": board.can_submit()[1],
            "steps_taken": len(board.history),
            "submitted_cleanly": toolbox.submitted,
            "verified_clauses": len(board.verified_clauses),
            "certified_y_plus": len(board.partition.y_plus_witnesses),
            "certified_y_minus": len(board.partition.y_minus_witnesses),
            "remaining_blocking_conflicts": len(board.blocking_conflicts()),
            "quarantined_tests": len(board.quarantine_reasons),
            "protected_f2p_count": len(board.protected_f2p),
            "rollback_count": len(board.rollbacks),
            "spec_backtracks": sum(
                1
                for h in board.history
                if h.tool == "update_shared_spec" or "correction" in h.data
            ),
        }

        return HarnessResult(
            task_id=spec.task_id,
            acceptance_suite=accept_suite if deliver else "",
            draft_suite=board.current_test_code,
            verification={
                "unverified": [
                    c.clause_id
                    for c in board.partition.must_hold
                    if c.clause_id not in board.verified_clauses
                ],
                "python_checks": getattr(board, "python_checks", {}),
                "collection_ok": getattr(board, "collected", None),
                "followup_errors": getattr(board, "followup_errors", []),
                "raises_route": getattr(board, "raises_route", {}),
                "quarantine": board.quarantine_reasons,
                "source_locations": [
                    [f, n] for f, n, _ in getattr(board, "source_lines", [])
                ],
                "span": getattr(board, "span", None),
                "concrete": [asdict(w) for w in getattr(board, "concrete", [])],
                "extension_errors": getattr(board, "extension_errors", []),
                "reports": board.reports,
                "residuals": board.residuals,
                "mutations": board.mutations,
                "mutation_candidates": getattr(board, "mutations_total", 0),
                "original": board.original,
            },
            audit_trace=[asdict(h) for h in board.history],
            exploratory_suite=explore_suite,
            partition=board.partition,
            causal_findings=board.causal_findings,
            witness_verdicts=board.witness_verdicts,
            protected_f2p_tests=sorted(board.protected_f2p),
            rollbacks=board.rollbacks,
            rounds_run=len(board.history),
            metrics=metrics,
        )

    def _budgeted(self, t):
        """Two specification turns, then a frozen contract, probes and a reserved final check."""
        b = t.board

        def step(name, n, args=None):
            return t.execute(AgentAction(name, args or {}), n)

        if not b.partition.must_hold:
            step("call_blind_challenger", 1)
        from .keyset import literal_alignment

        for c in b.partition.must_hold:
            if literal_alignment(c):
                step(
                    "update_shared_spec",
                    2,
                    dict(clause_id=c.clause_id, align_literals=True),
                )
                break
        _, b.residuals = residuals(b.spec_input, b.partition)
        b.audited = True
        # One blind call for every decidable boundary, independent of test code.
        judge = t.blind_judge

        def batch(questions):
            if not questions:
                return {}
            try:
                ans = judge.batch(
                    (
                        b.spec_input.requirement + "\n" + b.spec_input.public_docs
                    ).strip(),
                    questions,
                )
                return dict(zip(questions, ans))
            except (
                OSError,
                AttributeError,
                RuntimeError,
                ValueError,
                TypeError,
                subprocess.SubprocessError,
            ):
                return {}

        qs = []
        if not b.no_fid:
            for c in b.partition.must_hold:
                try:
                    probes, used = t.spec_verifier.extract_tight_boundaries(c)
                    if used:
                        qs.extend(x.question for x in probes)
                except (ValueError, TypeError, SyntaxError):
                    continue
            votes = batch(list(dict.fromkeys(qs)))

            class Answers:
                def batch(self, req, questions):
                    return [votes.get(q) for q in questions]

            t.blind_judge = Answers()
            step("verify_spec_with_z3", 2)
            if len(b.history) > 1 and b.history[-2].step == 2:
                fix = b.history.pop(-2)
                b.history[-1].data["correction"] = fix.args
        b.frozen = True
        if not b.current_test_code:
            step("author_tests", 3)
        if not b.current_test_code:
            failed = b.history.pop()
            step("author_tests", 3)
            b.history[-1].data["retry_after"] = failed.summary
        if not b.current_test_code:
            return
        boundary_ids = {
            w.witness_id
            for w in b.partition.y_plus_witnesses + b.partition.y_minus_witnesses
            if w.witness_id.startswith("boundary_")
        }
        if not b.no_positive:
            step("call_defender", 4)
        step("call_attacker", 5)
        p = b.partition
        lookup = {c.clause_id: c for c in p.must_hold}
        # Python-only claims need both executable predicate evidence and an independent vote.
        questions = {}
        for w in p.y_plus_witnesses + p.y_minus_witnesses:
            if w.witness_id in boundary_ids:
                continue
            c = lookup.get(w.clause_id)
            if not c or not (c.necessary_predicate or c.relational_law):
                continue
            if (
                c.value_type in ("int", "real", "bool", "float")
                and c.clause_id not in b.verified_clauses
                and not b.no_fid
            ):
                continue
            questions[w.witness_id] = (
                f"For {w.target_symbol} with arguments {w.input_binding or 'no arguments'}, is {w.observable} {w.value_expr} allowed? NO_RAISE means it returns normally."
            )
        extra = []
        runtime = t.sandbox
        sg = getattr(runtime, "sg", False)
        b.extension_errors = []
        if hasattr(runtime, "replay") and (sg or getattr(runtime, "base_aware", False)):
            from .complex_cases import candidates, span_gap, packet

            b.observe_names = (
                ["target"]
                if sg
                else sorted(
                    {
                        ep.split(":")[-1].split(".")[-1]
                        for ep in b.spec_input.entry_points
                    }
                )
            )
            try:
                observation = runtime.replay(
                    b.current_test_code, observe=b.observe_names
                )
                b.frames = observation.get("frames", [])
                inputs = observation.get("inputs", [])
                data, bindings = packet(b.spec_input, b.current_test_code, sg, inputs)
                b.span = span_gap(data["requirement"], bindings)
                extra = candidates(
                    self.backend, b.spec_input, b.current_test_code, sg, inputs
                )
            except (
                OSError,
                RuntimeError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                subprocess.SubprocessError,
            ) as e:
                b.extension_errors.append(str(e)[:130])
        reviews = batch(
            list(dict.fromkeys([*questions.values(), *(q for q, _ in extra)]))
        )
        from .models import EpistemicState

        b.concrete = []
        for q, w in extra:
            expected_vote = w.kind=="y_plus" if w.observable=="exception" else True
            if reviews.get(q) is expected_vote and not (b.no_positive and w.kind == "y_plus"):
                w.epistemic_state = (
                    EpistemicState.MUST_ACCEPT
                    if w.kind == "y_plus"
                    else EpistemicState.MUST_REJECT
                )
                b.concrete.append(w)
        b.python_checks = {}
        for attr in ("y_plus_witnesses", "y_minus_witnesses"):
            keep = []
            for w in getattr(p, attr):
                if w.witness_id in boundary_ids:
                    keep.append(w)
                    continue
                answer = reviews.get(questions.get(w.witness_id))
                if answer is (w.kind == "y_plus"):
                    keep.append(w)
                    b.python_checks[w.witness_id] = w.clause_id
            setattr(p, attr, keep)
        step("run_counterfactual_probe", 6)
        before = copy.deepcopy(b)

        def rank(board):
            hits = {
                (v.witness_id, v.test_name)
                for v in board.witness_verdicts
                if v.assertion_passed is not None
            }
            flags = {
                (v.witness_id, v.test_name)
                for v in board.witness_verdicts
                if v.flagged_issue
            }
            return hits, flags

        attempts, issues = rank(before)
        if (
            issues
            or getattr(b, "span", None)
            or any(
                x.kind
                in {"causal_issue", "base_conflict", "collection", "runtime_error"}
                for x in b.blocking_conflicts()
            )
        ):
            if any(x.kind in {"base_conflict","collection","runtime_error"} for x in b.blocking_conflicts()) and hasattr(runtime, "run") and (
                sg or getattr(runtime, "base_aware", False)
            ):
                try:
                    detail = " ".join(
                        [f.message for f in b.base_failures]
                        + [x.detail for x in b.blocking_conflicts()]
                    )
                    request = dict(
                        entries=b.spec_input.entry_points,
                        frames=getattr(b, "frames", []),
                        errors=detail,
                    )
                    b.source_lines = runtime.run(
                        dict(sg=sg, source_request=request)
                    ).get("lines", [])
                except (
                    OSError,
                    KeyError,
                    RuntimeError,
                    TypeError,
                    ValueError,
                    subprocess.SubprocessError,
                ) as e:
                    b.extension_errors.append(str(e)[:130])
            step("edit_test", 7)
        final = step("run_counterfactual_probe", 8)
        hits, flags = rank(b)
        recovered = getattr(before, "collected", None) is False and getattr(
            b, "collected", False
        )
        if (
            getattr(b, "span", None)
            and final.ok
            and b.current_test_code != before.current_test_code
        ):
            try:
                observed = runtime.replay(b.current_test_code, observe=b.observe_names)
                from .complex_cases import covers_span

                recovered = recovered or covers_span(b.span, observed.get("inputs", []))
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                pass
        if b.current_test_code != before.current_test_code and (
            (getattr(before, "collected", False) and not getattr(b, "collected", False))
            or not final.ok
            or not attempts <= hits
            or not flags <= issues
            or (issues and flags == issues and not recovered)
            or (
                not issues
                and not recovered
                and len(b.blocking_conflicts()) >= len(before.blocking_conflicts())
            )
        ):
            history = b.history
            b.__dict__.update(before.__dict__)
            b.history = history
            b.rollbacks.append(dict(tool="edit_test", reason="no_confirmed_gain"))
            # Restore the original, already probed snapshot and recheck it.
            rejected = b.history.pop()
            final = step("run_counterfactual_probe", 8)
            b.history[-1].data["rejected_candidate"] = rejected.summary
        try:
            t.submitted = final.ok and t._tool_submit({}).ok
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            t.submitted = False
            b.history[-1].data["submit_error"] = str(exc)[:200]
        b.history[-1].data["delivery"] = "verified" if t.submitted else "fallback"

    def _run_fixed_workflow(self, toolbox: BlindCourtToolBox) -> None:
        """Fixed linear workflow ablation: NO dynamic spec backtracking."""
        seq = [
            AgentAction("call_blind_challenger"),
            AgentAction("verify_spec_with_z3"),
        ]
        if toolbox.board.no_fid:
            seq.pop()
        elif toolbox.board.require_roles:
            seq.insert(1, AgentAction("audit_residuals"))
        if not toolbox.board.current_test_code.strip():
            seq.append(AgentAction("author_tests"))
        sides = (
            []
            if not toolbox.board.require_roles
            else (
                [AgentAction("call_defender")] if not toolbox.board.no_positive else []
            )
            + [AgentAction("call_attacker")]
        )
        seq.extend(sides)
        seq.extend(
            [
                AgentAction("run_counterfactual_probe"),
                AgentAction("edit_test"),
                *sides,
                AgentAction("run_counterfactual_probe"),
                AgentAction("submit"),
            ]
        )
        for step, act in enumerate(seq[: self.max_steps], start=1):
            toolbox.execute(act, step)
            if toolbox.submitted:
                break

    def _run_autonomous_agent(self, toolbox: BlindCourtToolBox) -> None:
        """Autonomous Harness-Constrained Agent loop driven by policy or LLMBackend."""
        for step in range(1, self.max_steps + 1):
            obs = toolbox.board.summarize(step)
            if self.policy is not None:
                action = self.policy(obs, TOOL_NAMES)
            else:
                try:
                    action = self._backend_or_heuristic_policy(obs)
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    RuntimeError,
                    subprocess.SubprocessError,
                ) as e:
                    action = AgentAction("invalid_action", rationale=str(e)[:120])
            toolbox.execute(action, step)
            if toolbox.submitted:
                break

    def _backend_or_heuristic_policy(self, obs: Dict[str, Any]) -> AgentAction:
        """Delegate action choice to backend.decide_next_action if implemented, else conflict-driven default."""
        if hasattr(self.backend, "decide_next_action"):
            raw = self.backend.decide_next_action(obs, TOOL_NAMES)  # type: ignore[attr-defined]
            if isinstance(raw, AgentAction):
                return raw
            if isinstance(raw, dict) and "tool" in raw:
                return AgentAction(
                    tool=str(raw["tool"]),
                    args=dict(raw.get("args", {})),
                    rationale=str(raw.get("rationale", "")),
                )
        # Conflict-driven fallback policy
        if not obs["clauses"]:
            return AgentAction(
                "call_blind_challenger", rationale="bootstrap shared spec"
            )
        unverified = [
            c["clause_id"] for c in obs["clauses"] if not c["verified"] or c["stale"]
        ]
        if unverified:
            return AgentAction(
                "verify_spec_with_z3",
                {"clause_id": unverified[0]},
                "verify unverified spec clause",
            )
        if not obs["has_test_code"]:
            return AgentAction(
                "author_tests", rationale="author initial tests from verified spec"
            )
        if not obs["probed_since_last_edit"]:
            return AgentAction(
                "run_counterfactual_probe",
                rationale="probe tests against certified witnesses",
            )
        if any(
            c["severity"] == "blocking"
            and c["kind"]
            in {"over_constrained", "weak_assertion", "causal_issue", "base_conflict"}
            for c in obs["open_conflicts"]
        ):
            return AgentAction("edit_test", rationale="resolve blocking test conflicts")
        return AgentAction("submit", rationale="all checks passed")
