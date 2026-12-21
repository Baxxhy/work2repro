"""Shared Working-Memory Blackboard for the Spec-Centric Harness-Constrained Agent.

Maintains:
- The live Shared Formal Specification (EpistemicPartition + verification status)
- The current candidate test suite & protected F2P set
- Open Conflicts Queue (spec mismatches, y+ over-constraints, y- weak assertions,
  causal audit issues, Base runtime conflicts)
- Spec-Invalidation Cascade: modifying any clause automatically marks dependent
  tests/witnesses stale so they must be re-verified before `submit()`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Set

from .models import (
    BaseFailureTrace,
    BlindSpecInput,
    CausalAuditFinding,
    ClauseVerdict,
    EpistemicPartition,
)


@dataclass
class OpenConflict:
    """A concrete, actionable conflict on the Shared Blackboard."""

    conflict_id: str
    kind: str  # "spec_boundary_mismatch", "z3_conflict", "over_constrained", "weak_assertion", "causal_issue", "base_conflict"
    severity: str  # "blocking" or "advisory"
    clause_id: Optional[str]
    test_name: Optional[str]
    detail: str
    witness_value: Optional[str] = None


@dataclass
class ActionRecord:
    """Audit trail entry for every tool invocation by the Agent."""

    step: int
    tool: str
    args: Dict[str, Any]
    ok: bool
    summary: str
    data: Dict[str, Any] = field(default_factory=dict)
    rationale: str = ""


class SharedSpecBoard:
    """Live Shared Blackboard connecting Part 1 (Spec Verification) and Part 2 (Adversarial Testing)."""

    def __init__(
        self,
        spec_input: BlindSpecInput,
        initial_partition: Optional[EpistemicPartition] = None,
        initial_test_code: str = "",
        base_failures: Optional[List[BaseFailureTrace]] = None,
        max_steps: int = 8,
    ) -> None:
        self.spec_input = spec_input
        self.partition: EpistemicPartition = initial_partition or EpistemicPartition()
        self.current_test_code: str = initial_test_code
        self.base_failures: List[BaseFailureTrace] = list(base_failures or [])
        self.max_steps = max_steps

        self.verified_clauses: Set[str] = set()
        self.stale_clauses: Set[str] = set()
        self.probed_since_last_edit: bool = False
        self.challenger_called: bool = False

        self.causal_findings: List[CausalAuditFinding] = []
        self.witness_verdicts: List[ClauseVerdict] = []
        self.protected_f2p: Set[str] = set()
        self.quarantine_reasons: Dict[str, str] = {}
        self.open_conflicts: List[OpenConflict] = []
        self.rollbacks: List[Dict[str, Any]] = []
        self.history: List[ActionRecord] = []
        self.audited = False
        self.reports = {}
        self.residuals = []
        self.mutations = []
        self.version = 0
        self.last_probe = None
        self.sides = set()
        self.covered = set()
        self.blocked = []
        self.require_roles = False
        self.no_positive = False
        self.no_fid = False
        self.no_rollback = False
        self.no_blind = False
        self.preserved = {}
        self.original = initial_test_code
        self.initial_failures = list(self.base_failures)
        self.revision_hits = set()
        self.negative_history = {}
        self.bound_witnesses = []
        self.total_decisive = 0

    def invalidate(self):
        self.version += 1
        self.probed_since_last_edit = False
        self.last_probe = None
        self.covered.clear()
        self.quarantine_reasons.clear()
        self.causal_findings.clear()
        self.witness_verdicts.clear()
        self.open_conflicts = [
            c
            for c in self.open_conflicts
            if c.kind
            not in {
                "causal_issue",
                "base_conflict",
                "weak_assertion",
                "over_constrained",
            }
        ]

    def reject_clause_cache(self, cid):
        self.verified_clauses.discard(cid)
        self.reports.pop(cid, None)
        for attr in ("y_plus_witnesses", "y_minus_witnesses"):
            setattr(
                self.partition,
                attr,
                [w for w in getattr(self.partition, attr) if w.clause_id != cid],
            )
        stale = {w.witness_id for w in self.bound_witnesses if w.clause_id == cid}
        self.bound_witnesses = [w for w in self.bound_witnesses if w.clause_id != cid]
        self.witness_verdicts = [
            v for v in self.witness_verdicts if v.witness_id not in stale
        ]
        self.covered.discard(cid)
        self.version += 1
        self.last_probe = None
        self.probed_since_last_edit = False
        self.open_conflicts = [x for x in self.open_conflicts if x.clause_id != cid]

    def mark_spec_updated(self, clause_id: str) -> None:
        """Spec-Invalidation Cascade: modifying a clause invalidates prior probe results."""
        # A changed requirement invalidates only the historical checks justified by that clause.
        self.negative_history = {
            k: w for k, w in self.negative_history.items() if w.clause_id != clause_id
        }
        self.reject_clause_cache(clause_id)
        self.stale_clauses.add(clause_id)
        self.probed_since_last_edit = False
        self.challenger_called = False
        # Drop stale conflicts tied to this clause; fresh verification will re-populate
        self.open_conflicts = [
            c for c in self.open_conflicts if c.clause_id != clause_id
        ]

    def mark_test_updated(self, new_code: str) -> None:
        self.current_test_code = new_code
        if not self.original:
            self.original = new_code
        self.invalidate()
        if new_code != self.original:
            self.base_failures = []
        self.sides.clear()

    def set_conflicts_for_kind(
        self, kind: str, new_conflicts: List[OpenConflict]
    ) -> None:
        self.open_conflicts = [c for c in self.open_conflicts if c.kind != kind]
        self.open_conflicts.extend(new_conflicts)

    def blocking_conflicts(self) -> List[OpenConflict]:
        return [c for c in self.open_conflicts if c.severity == "blocking"]

    def can_submit(self) -> tuple:
        """Hard programmatic Submit Gate: returns (allowed, reasons)."""
        reasons: List[str] = []
        if not self.current_test_code.strip():
            reasons.append("empty_test_suite")
        if not self.partition.must_hold:
            reasons.append("no_grounded_obligations")
        if self.require_roles and not self.no_fid and not self.audited:
            reasons.append("audit_residuals_required")

        if self.last_probe != self.version:
            reasons.append("stale_probe")
        if not self.covered:
            reasons.append("no_executed_witness")
        if (
            self.require_roles
            and not ({"negative"} if self.no_positive else {"positive", "negative"})
            <= self.sides
        ):
            reasons.append("missing_adversarial_role")
        if self.stale_clauses:
            reasons.append(f"unverified_modified_clauses:{sorted(self.stale_clauses)}")
        unverified = [
            c.clause_id
            for c in self.partition.must_hold
            if not self.no_fid and c.clause_id not in self.verified_clauses
        ]
        unseen = [
            c.clause_id
            for c in self.partition.must_hold
            if c.clause_id not in self.covered
        ]
        if unseen:
            reasons.append("unexercised:" + str(unseen))
        if unverified:
            reasons.append(f"unverified_spec_clauses:{unverified}")
        if not self.probed_since_last_edit:
            reasons.append("tests_not_probed_since_last_edit")
        blockers = self.blocking_conflicts()
        if blockers:
            reasons.append(
                f"blocking_conflicts_remaining:{[b.conflict_id for b in blockers]}"
            )
        return (len(reasons) == 0), reasons

    def summarize(self, step: int) -> Dict[str, Any]:
        """Compact observation snapshot fed to the Agent at each decision step."""
        return {
            "task_id": self.spec_input.task_id,
            "step": step,
            "remaining_steps": max(0, self.max_steps - step + 1),
            "requirement": self.spec_input.requirement,
            "entry_points": self.spec_input.entry_points,
            "current_code": self.current_test_code,
            "spec_version": self.version,
            "missing_fragments": self.residuals[:8],
            "mutations": self.mutations[:8],
            "roles": sorted(self.sides),
            "verified_evidence": self.reports,
            "covered": sorted(self.covered),
            "quarantine": self.quarantine_reasons,
            "base_failures": [asdict(v) for v in self.base_failures][:8],
            "submit_blockers": self.can_submit()[1],
            "checks": [asdict(v) for v in self.witness_verdicts][:15],
            "clauses": [
                {
                    **asdict(c),
                    "law": c.relational_law or c.necessary_predicate,
                    "verified": c.clause_id in self.verified_clauses,
                    "stale": c.clause_id in self.stale_clauses,
                }
                for c in self.partition.must_hold
            ],
            "certified_witnesses": {
                "y_plus": len(self.partition.y_plus_witnesses),
                "y_minus": len(self.partition.y_minus_witnesses),
                "rejected": len(self.partition.rejected_witnesses),
            },
            "has_test_code": bool(self.current_test_code.strip()),
            "probed_since_last_edit": self.probed_since_last_edit,
            "protected_f2p": sorted(self.protected_f2p),
            "open_conflicts": [asdict(c) for c in self.open_conflicts],
            "recent_actions": [asdict(a) for a in self.history[-4:]],
        }
