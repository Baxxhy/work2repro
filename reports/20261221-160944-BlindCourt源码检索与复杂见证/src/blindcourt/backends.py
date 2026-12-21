"""Pluggable LLM backends for BlindCourt: CodexCLIBackend & MockLLMBackend."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import (
    BlindSpecInput,
    CausalAuditFinding,
    ClauseVerdict,
    EpistemicPartition,
)


def _strip_fences(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^```(?:json|py|python)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    return s.strip()


class LLMBackend(ABC):
    """Abstract interface enforcing strict role separation."""

    @abstractmethod
    def build_blind_epistemic_partition(
        self, spec: BlindSpecInput
    ) -> EpistemicPartition:
        """Blindfolded Devil's Advocate + Saboteur: NEVER sees candidate test code."""

    @abstractmethod
    def author_causal_tests(
        self, spec: BlindSpecInput, partition: EpistemicPartition
    ) -> str:
        """Causal Test Counsel: generates initial pytest suite with causal contrastive pairs."""

    @abstractmethod
    def refine_tests(
        self,
        spec: BlindSpecInput,
        partition: EpistemicPartition,
        current_test_code: str,
        causal_findings: List[CausalAuditFinding],
        flagged_verdicts: List[ClauseVerdict],
        protected_f2p: List[str],
        dof_base_conflicts: List[str],
    ) -> str:
        """Targeted surgical refiner under Referee Harness anti-cheating constraints."""


BLIND_DEVIL_PROMPT = """You are the Blindfolded Devil's Advocate & Saboteur in BlindCourt.
You CANNOT see any test code. Given ONLY the requirement, entry points, and public docs, return JSON:
{
  "must_hold": [
    {
      "clause_id": "C1",
      "quote": "exact short quote from requirement/docs",
      "precondition": "when clause applies",
      "control_factor": "parameter/input factor controlling effect",
      "observable_effect": "end-to-end observable effect",
      "necessary_predicate": "side-effect-free Python bool expr over variable y (empty if non-scalar)",
      "relational_law": "optional numeric/relational law over y (checked by Z3)",
      "sufficient_predicate": "optional sufficient compliance predicate over y (empty if not sufficient)",
      "optional_default_arg": "optional arg name if default behavior specified else null",
      "toggle_arg": "boolean switch arg name if On/Off specified else null"
    }
  ],
  "free_dof": [
    {"dof_id": "D1", "dimension": "...", "rationale": "why under-specified", "clause_id": "C1", "target_symbol": "leaf_func_name", "observable": "return", "example_compliant_variants": []}
  ],
  "undefined_domains": [
    {"domain_id": "U1", "condition": "input condition not specified by doc", "rationale": "...", "disallowed_assumption": "..."}
  ],
  "y_plus_witnesses": [
    {"witness_id": "YP1", "clause_id": "C1", "kind": "y_plus", "target_symbol": "leaf_func_name", "value_expr": "Python literal", "input_binding": "exact arg expr e.g. 1 or x=1", "dof_id": "D1", "observable": "return", "rationale": "compliant lazy/alternative output varying only Free-DOF"}
  ],
  "y_minus_witnesses": [
    {"witness_id": "YM1", "clause_id": "C1", "kind": "y_minus", "target_symbol": "leaf_func_name", "value_expr": "Python literal", "input_binding": "exact arg expr e.g. 1 or x=1", "observable": "return", "rationale": "deceptive violating output mimicking surface keywords while breaking Must-Hold"}
  ]
}
Return ONLY valid JSON without markdown fences."""

AUTHOR_PROMPT = """You are the Causal Test Counsel in BlindCourt.
Import target functions directly by name using from ... import ..., preserve concrete argument bindings for probes when applicable. Write a self-contained pytest module for the requirement using ONLY documented public APIs.
Rules:
1. Construct CAUSAL CONTRASTIVE PAIRS for every Must-Hold clause:
   - Default-Unmasking: omit optional_default_arg in one case and pass it explicitly in another.
   - Switch Contrast: toggle toggle_arg True vs False on the SAME non-degenerate input and assert end-to-end difference.
2. NEVER hardcode Free-DOF dimensions (exact float confidence, unspecified error messages, unspecified formatting).
3. NEVER write pytest.raises(...) for Undefined-Domain inputs unless the requirement explicitly mandates that exception.
4. NEVER derive expected values by calling the same target function on both sides of ==.
Return ONLY valid Python pytest code without markdown fences."""

REFINE_PROMPT = """You are the Surgical Test Refiner in BlindCourt.
Fix ONLY the reported issues in the candidate pytest module:
- For `over_constrained` (failed on certified compliant y+): relax ONLY the over-strict assertion conjunct along Free-DOF while preserving the test input.
- For `weak_assertion` (passed on deceptive violating y-): strengthen the assertion into a relational/semantic predicate that rejects y- while accepting y+.
- For `default_masking` / `missing_switch_contrast` / `circular_oracle`: add or repair the missing causal contrastive test.
HARD ANTI-CHEATING RULES (enforced by Harness rollback):
- NEVER delete or weaken any test listed in `protected_f2p`.
- NEVER weaken assertions so that previously killed y- witnesses pass.
Return ONLY the full revised Python pytest module without markdown fences."""


SG_AUTHOR = """Return Python source only. Use a real module-level callable named target, build_cases() yielding dictionaries with args tuple and kwargs dictionary only, and check_case(case) which calls target(*case['args'], **case['kwargs']) and asserts specified observable effects. Include the bound inputs and causal pairs. Do not use pytest test_* discovery or tautologies."""
SG_REFINE = """ Repair only the reported violations in the given SG module, retain earlier detections and protected cases."""


class CodexCLIBackend(LLMBackend):
    """Production backend wrapping `codex exec` (supports blackbox and repo_explore modes)."""

    def __init__(
        self,
        model: str = "gpt-6-luna",
        reasoning_effort: str = "medium",
        allow_repo_tools: bool = False,
        repo_cwd: Optional[Path] = None,
        timeout_sec: int = 270,
    ) -> None:
        self.sg = False
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.allow_repo_tools = allow_repo_tools
        self.repo_cwd = repo_cwd
        self.timeout_sec = timeout_sec

    def _invoke(self, prompt: str, allow_tools: bool = False) -> str:
        if getattr(self, "remaining_calls", None) is not None:
            if self.remaining_calls <= 0:
                raise RuntimeError("model_budget_exhausted")
            self.remaining_calls -= 1
        with tempfile.TemporaryDirectory(prefix="blindcourt-codex-") as td:
            out_file = Path(td) / "answer.txt"
            cwd = str(self.repo_cwd) if (allow_tools and self.repo_cwd) else td
            cmd = [
                "codex",
                "exec",
                "--ephemeral",
                "--skip-git-repo-check",
                "--ignore-user-config",
                "-s",
                "read-only",
                "-m",
                self.model,
                "-c",
                f'model_reasoning_effort="{self.reasoning_effort}"',
                "-c",
                'web_search="disabled"',
            ]
            if not allow_tools:
                for feat in ("shell_tool", "unified_exec", "plugins", "multi_agent"):
                    cmd += ["--disable", feat]
            cmd += ["-o", str(out_file), "-"]
            proc = subprocess.run(
                cmd,
                cwd=cwd,
                input=prompt,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=self.timeout_sec,
            )
            if proc.returncode != 0 or not out_file.exists():
                raise RuntimeError(
                    f"codex exec failed rc={proc.returncode}: {proc.stdout[-300:]}"
                )
            return _strip_fences(out_file.read_text())

    def build_blind_epistemic_partition(
        self, spec: BlindSpecInput
    ) -> EpistemicPartition:
        from .roles import EXTRACT, unpack

        if getattr(self, "context_calls", None):
            msg = (
                EXTRACT
                + """ Extract compact rules prioritizing up to 5 checkable behaviors for supplied calls including invalid calls with explicitly required exceptions. Use EXACT receiver and argument spelling from the calls. For a condition that is hard to express, use a concrete argument guard e.g. len(args)==0 or args == (1,) and bind only that example. No imports. Do not conflate the returned object with one of its fields. No assertions are provided."""
            )
            data = dict(
                requirement=spec.requirement,
                entries=spec.entry_points,
                calls=self.context_calls,
                sg=self.sg,
            )
            if spec.public_docs:
                data["docs"] = spec.public_docs
            return unpack(json.loads(self._invoke(msg + json.dumps(data))))
        return unpack(
            json.loads(
                self._invoke(
                    EXTRACT
                    + "\n"
                    + json.dumps(
                        dict(
                            requirement=spec.requirement,
                            docs=spec.public_docs,
                            entries=spec.entry_points,
                            sg=self.sg,
                        )
                    )
                )
            )
        )

    def supplement(self, spec, missing, partition):
        from .roles import EXTRACT, unpack

        obj = dict(
            text=spec.requirement,
            docs=spec.public_docs,
            entries=spec.entry_points,
            sg=self.sg,
            missing=missing,
            used=[c.clause_id for c in partition.must_hold],
        )
        return unpack(
            json.loads(
                self._invoke(
                    EXTRACT
                    + " Extract ONLY uncovered target obligations. Use NEW unique ids. "
                    + json.dumps(obj)
                )
            )
        )

    def retranslate(self, spec, texts):
        from .roles import EXTRACT, unpack

        raw = self._invoke(
            EXTRACT
            + " Independently translate EACH variant. Return a JSON array of partitions in order. "
            + json.dumps(dict(entries=spec.entry_points, variants=texts))
        )
        return [unpack(v) for v in json.loads(raw)]

    def propose_side(self, request, positive, disclosed=None):
        from .roles import request_side

        return request_side(self, request, positive, disclosed)

    def batch(self, requirement, questions):
        raw = self._invoke(
            "Using only the original text judge each observation. Reply JSON array of strings ALLOWED, FORBIDDEN or UNKNOWN in order. No inferred constraints. "
            + json.dumps(dict(text=requirement, questions=questions))
        )
        if len(questions)==1 and raw.strip().strip('"').upper() in {"ALLOWED","FORBIDDEN","UNKNOWN"}:
            raw=json.dumps([raw.strip().strip('"').upper()])
        return [
            {"ALLOWED": True, "FORBIDDEN": False}.get(str(v).upper())
            for v in json.loads(raw)
        ]

    def author_causal_tests(
        self, spec: BlindSpecInput, partition: EpistemicPartition
    ) -> str:
        payload = {
            "requirement": spec.requirement,
            "entry_points": spec.entry_points,
            "public_docs": spec.public_docs,
            "must_hold": [c.__dict__ for c in partition.must_hold],
            "free_dof": [d.__dict__ for d in partition.free_dof],
            "undefined_domains": [u.__dict__ for u in partition.undefined_domains],
        }
        return self._invoke(
            f"{SG_AUTHOR if self.sg else AUTHOR_PROMPT}\n\nINPUT:\n{json.dumps(payload, ensure_ascii=False)}",
            allow_tools=self.allow_repo_tools,
        )

    def refine_tests(
        self,
        spec: BlindSpecInput,
        partition: EpistemicPartition,
        current_test_code: str,
        causal_findings: List[CausalAuditFinding],
        flagged_verdicts: List[ClauseVerdict],
        protected_f2p: List[str],
        dof_base_conflicts: List[str],
    ) -> str:
        witness_index = {
            w.witness_id: {
                "witness_id": w.witness_id,
                "clause_id": w.clause_id,
                "kind": w.kind,
                "target_symbol": w.target_symbol,
                "value_expr": w.value_expr,
                "input_binding": w.input_binding,
                "rationale": w.rationale,
            }
            for w in (partition.y_plus_witnesses + partition.y_minus_witnesses)
        }
        enriched_verdicts = []
        for v in flagged_verdicts:
            item = dict(v.__dict__)
            if v.witness_id in witness_index:
                item["witness"] = witness_index[v.witness_id]
            enriched_verdicts.append(item)

        payload = {
            "requirement": spec.requirement,
            "entry_points": spec.entry_points,
            "current_test_code": current_test_code,
            "causal_findings": [f.__dict__ for f in causal_findings],
            "flagged_witness_verdicts": enriched_verdicts,
            "protected_f2p": protected_f2p,
            "dof_base_conflicts": dof_base_conflicts,
            "masked_context": getattr(self, "masked_context", {}),
            "repair_instruction": "Repair collection failures, wrong imports, mock paths and attribute accesses using actual documented public API. Preserve other test bodies including exploratory tests, all inputs and exceptions. Do not make tests pass by copying Base, deleting tests, skipping, or weakening checks. For SG bind target to an actual callable, including a bound method when appropriate.",
            "free_dof": [d.__dict__ for d in partition.free_dof],
        }
        return self._invoke(
            f"{REFINE_PROMPT if not self.sg else SG_AUTHOR + SG_REFINE}\n\nREFINEMENT INPUT:\n{json.dumps(payload, ensure_ascii=False)}",
            allow_tools=self.allow_repo_tools,
        )

    def decide_next_action(
        self, obs: Dict[str, Any], available_tools: List[str]
    ) -> Dict[str, Any]:
        """Agent policy call: choose the next tool action based on live SharedSpecBoard state."""
        prompt = (
            "You are the controller of a Harness-Constrained Testing Agent. "
            "Use submit_blockers. First call_blind_challenger {} to extract. audit_residuals {} supplements missed obligations and checks deletion. "
            "verify_spec_with_z3 {} checks ALL rules; inspect_context {query} searches public text. "
            "update_shared_spec {clause_id,necessary_predicate,relational_law,precondition,input_binding} corrects one rule. For literal_alignment_required pass clause_id and align_literals=true to restore exact quoted keys, then verify again. Use executable Python expressions over y only. Never use natural language as a predicate. Keep the exact target_symbol, and bind positional/keyword arguments as Python literals. "
            "author_tests {} writes the draft. Request call_defender {} and call_attacker {} separately. "
            "run_counterfactual_probe {} executes witnesses; edit_test {} revises; submit {} commits when ready. "
            "When submit_blockers is empty, submit immediately. Use tools only from the list. Never repeat an unchanged action. Before spending final step request submit. "
            "Given the live SharedSpecBoard observation and available_tools, decide the single best next tool call. "
            "If `spec_boundary_mismatch` is in open_conflicts, call `update_shared_spec` to fix the spec BEFORE editing tests. "
            "If `over_constrained` or `weak_assertion` is in open_conflicts, call `edit_test` (or `update_shared_spec` if the spec itself contradicts the requirement). "
            'Return ONLY JSON: {"tool": "...", "args": {...}, "rationale": "..."} without markdown fences.\n\n'
            f"AVAILABLE TOOLS: {json.dumps(available_tools)}\n"
            f"OBSERVATION:\n{json.dumps(obs, ensure_ascii=False)}"
        )
        raw = self._invoke(prompt, allow_tools=False)
        return json.loads(raw)

    def judge_boundary_blind(
        self, requirement: str, question: str, value: Any
    ) -> Optional[bool]:
        """Blind boundary oracle: answers ALLOWED / FORBIDDEN / UNKNOWN from NL requirement ONLY."""
        prompt = (
            "Answer strictly from the natural language requirement. Do NOT assume unstated rules.\n"
            f"{question}\n"
            "Return ONLY one word: ALLOWED, FORBIDDEN, or UNKNOWN."
        )
        ans = self._invoke(prompt, allow_tools=False).strip().upper()
        if ans.startswith("ALLOW"):
            return True
        if ans.startswith("FORBID"):
            return False
        return None


class MockLLMBackend(LLMBackend):
    """Deterministic offline backend for unit & integration testing (zero LLM cost)."""

    def __init__(
        self,
        partition: EpistemicPartition,
        initial_code: str = "",
        refined_codes: Optional[List[str]] = None,
    ) -> None:
        self._partition = partition
        self._initial_code = initial_code
        self._refined_codes = list(refined_codes or [])
        self.refine_calls: List[Dict[str, Any]] = []

    def build_blind_epistemic_partition(
        self, spec: BlindSpecInput
    ) -> EpistemicPartition:
        return self._partition

    def author_causal_tests(
        self, spec: BlindSpecInput, partition: EpistemicPartition
    ) -> str:
        return self._initial_code

    def refine_tests(
        self,
        spec: BlindSpecInput,
        partition: EpistemicPartition,
        current_test_code: str,
        causal_findings: List[CausalAuditFinding],
        flagged_verdicts: List[ClauseVerdict],
        protected_f2p: List[str],
        dof_base_conflicts: List[str],
    ) -> str:
        self.refine_calls.append(
            {
                "causal_findings": causal_findings,
                "flagged_verdicts": flagged_verdicts,
                "protected_f2p": protected_f2p,
                "dof_base_conflicts": dof_base_conflicts,
            }
        )
        if self._refined_codes:
            return self._refined_codes.pop(0)
        return current_test_code
