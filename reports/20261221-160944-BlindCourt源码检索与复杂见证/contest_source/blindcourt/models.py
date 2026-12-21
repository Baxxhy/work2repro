"""Typed data models for BlindCourt.

Information isolation is enforced structurally: BlindSpecInput contains ONLY
the requirement text, public API signatures, and optional public docstrings.
It physically has NO field for candidate test code or assertions, guaranteeing
that Blindfolded Devil's Advocate and Saboteur roles cannot echo test assertions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class EpistemicState(str, Enum):
    MUST_ACCEPT = "must_accept"
    MUST_REJECT = "must_reject"
    UNKNOWN = "unknown"


class ConflictVerdict(str, Enum):
    PROTECTED_F2P = "protected_f2p"  # Violates Must-Hold -> lock as true bug witness
    DOF_OVERCONSTRAINED = (
        "dof_overconstrained"  # Fails on Free-DOF -> relax assertion clause
    )
    UNDEFINED_QUARANTINE = (
        "undefined_quarantine"  # Out-of-domain / undocumented exception -> exploratory
    )
    PRE_TARGET_HYGIENE = (
        "pre_target_hygiene"  # Setup/import/call error before target -> routine fix
    )
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class BlindSpecInput:
    """Strict blindfolded input: NO test code, NO assertions, NO gold/head code."""

    task_id: str
    requirement: str
    entry_points: List[str]
    public_docs: str = ""
    repo_context: str = ""


@dataclass
class MustHoldClause:
    """An atomic requirement obligation backed by a literal quote from the spec."""

    clause_id: str
    quote: str
    precondition: str
    control_factor: str
    observable_effect: str
    necessary_predicate: str  # Safe Python boolean expr over `y` (e.g. "isinstance(y, list) and all('@' in s for s in y)")
    relational_law: str = (
        ""  # Optional symbolic law (e.g. "y == 1" or "recommended >= single")
    )
    sufficient_predicate: str = ""  # Optional sufficient compliance predicate over `y`
    optional_default_arg: Optional[str] = (
        None  # If clause specifies default behavior when arg omitted
    )
    toggle_arg: Optional[str] = None  # If clause specifies On/Off switch behavior

    value_type: str = "real"
    target_symbol: str = ""
    observable: str = "return"
    input_binding: Optional[str] = None
    domain: str = "True"
    input_type: Optional[str] = "unknown"
    input_domain: str = "True"


@dataclass
class FreeDOF:
    """An explicitly under-specified degree of freedom allowed across compliant implementations."""

    dof_id: str
    dimension: str
    rationale: str
    clause_id: Optional[str] = None  # Clause this DOF applies to
    target_symbol: Optional[str] = None  # Target symbol whose output this DOF governs
    observable: Optional[str] = (
        None  # Specific observable channel (e.g. "return", "log", "exception_msg")
    )
    example_compliant_variants: List[Any] = field(default_factory=list)


@dataclass
class UndefinedDomain:
    """An input condition or error behavior NOT specified by the requirement."""

    domain_id: str
    condition: str
    rationale: str
    disallowed_assumption: str = (
        ""  # e.g. "pytest.raises(ValueError) on out-of-range index"
    )

    input_predicate: str = ""
    target_symbol: str = ""


@dataclass
class WitnessCase:
    """A concrete counterfactual output witness (y+ compliant or y- violating)."""

    witness_id: str
    clause_id: str
    kind: str  # "y_plus" (compliant DOF variant) or "y_minus" (deceptive violating output)
    target_symbol: str
    value_expr: str  # Python literal/expression evaluating to observed value y
    rationale: str
    input_binding: Optional[str] = (
        None  # Optional input/arg binding (e.g. "1" or "single_timeout=20")
    )
    dof_id: Optional[str] = None  # Optional FreeDOF id justifying y_plus compliance
    observable: str = (
        "return"  # Observable channel this witness targets (e.g. "return", "log")
    )
    epistemic_state: EpistemicState = EpistemicState.UNKNOWN
    filter_reason: str = ""


@dataclass
class EpistemicPartition:
    """Three-valued requirement partition output by Design Point 1."""

    must_hold: List[MustHoldClause] = field(default_factory=list)
    free_dof: List[FreeDOF] = field(default_factory=list)
    undefined_domains: List[UndefinedDomain] = field(default_factory=list)
    y_plus_witnesses: List[WitnessCase] = field(default_factory=list)
    y_minus_witnesses: List[WitnessCase] = field(default_factory=list)
    rejected_witnesses: List[WitnessCase] = field(default_factory=list)
    consistency_conflicts: List[str] = field(default_factory=list)


@dataclass
class ClauseVerdict:
    """Execution result of injecting a single witness into a real Python test assertion."""

    test_name: str
    witness_id: str
    witness_kind: str  # "y_plus" or "y_minus"
    assertion_passed: Optional[
        bool
    ]  # True=passed, False=AssertionError, None=runtime/setup error
    flagged_issue: Optional[str]  # "over_constrained", "weak_assertion", or None
    detail: str = ""


@dataclass
class CausalAuditFinding:
    """Static AST finding from the Causal Contrast Auditor."""

    kind: str  # "default_masking", "missing_switch_contrast", "circular_oracle", "undefined_raises"
    test_name: str
    detail: str
    severity: str = "warning"


@dataclass
class BaseFailureTrace:
    """Runtime failure trace on Base (only used in Base-Aware mode; never Head)."""

    test_name: str
    exception_type: str
    message: str
    observed_value_repr: Optional[str] = None
    reached_target: bool = True
    target_symbol: str = ""
    observable: str = ""
    input_binding: Optional[str] = None


@dataclass
class HarnessResult:
    """Final auditable output of BlindCourtHarness."""

    task_id: str
    acceptance_suite: str
    exploratory_suite: str
    partition: EpistemicPartition
    causal_findings: List[CausalAuditFinding]
    witness_verdicts: List[ClauseVerdict]
    protected_f2p_tests: List[str]
    rollbacks: List[Dict[str, Any]]
    rounds_run: int
    metrics: Dict[str, Any] = field(default_factory=dict)

    audit_trace: List[Dict[str, Any]] = field(default_factory=list)
    draft_suite: str = ""
    verification: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
