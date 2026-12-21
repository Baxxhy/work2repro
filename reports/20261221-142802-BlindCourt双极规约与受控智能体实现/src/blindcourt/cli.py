"""Command-line entry point for BlindCourt."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent import SpecGuidedAgent
from .backends import CodexCLIBackend
from .models import BaseFailureTrace, BlindSpecInput
from .referee import BlindCourtHarness


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run BlindCourt Spec-Centric Agent or Referee Harness."
    )
    parser.add_argument(
        "--spec-json",
        required=True,
        help="Path to JSON containing task_id, requirement, entry_points, public_docs.",
    )
    parser.add_argument(
        "--draft-test",
        default=None,
        help="Optional path to an existing pytest draft (e.g. from Codex baseline).",
    )
    parser.add_argument(
        "--base-failures-json",
        default=None,
        help="Optional path to BaseFailureTrace list JSON (Base-Aware mode).",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Output directory for acceptance_suite, exploratory_suite, and audit_report.json.",
    )
    parser.add_argument(
        "--mode", choices=["blackbox", "repo_explore", "base_aware"], default="blackbox"
    )
    parser.add_argument(
        "--orchestration",
        choices=["agent", "workflow", "legacy_harness"],
        default="agent",
    )
    parser.add_argument(
        "--repo-cwd",
        default=None,
        help="Repository path when mode=repo_explore or base_aware.",
    )
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--max-rounds", type=int, default=16)
    parser.add_argument(
        "--ablation",
        choices=["full", "no_fid", "no_positive", "no_blind", "no_rollback"],
        default="full",
    )
    parser.add_argument(
        "--runtime-image",
        help="Local image for an isolated, already masked or Base-only repository.",
    )
    parser.add_argument("--sg", action="store_true")
    args = parser.parse_args()
    if args.max_rounds < 1:
        parser.error("--max-rounds must be positive")
    if not args.runtime_image or not args.repo_cwd:
        parser.error(
            "Provide --runtime-image and --repo-cwd for isolated probing. In blackbox mode supply a public interface-only directory."
        )
    out_dir = Path(args.out_dir)
    if any(
        (out_dir / name).exists()
        for name in [
            "test_acceptance.py",
            "test_exploratory.py",
            "draft.py",
            "audit_report.json",
        ]
    ):
        parser.error("use a new output directory to avoid mixing stale results")

    spec_data = json.loads(Path(args.spec_json).read_text())
    spec = BlindSpecInput(
        task_id=spec_data["task_id"],
        requirement=spec_data["requirement"],
        entry_points=spec_data.get("entry_points", []),
        public_docs=spec_data.get("public_docs", ""),
        repo_context=spec_data.get("repo_context", ""),
    )
    initial_code = Path(args.draft_test).read_text() if args.draft_test else None
    base_failures = None
    if args.base_failures_json:
        if args.mode != "base_aware":
            parser.error("Base traces require --mode base_aware")
        raw_bf = json.loads(Path(args.base_failures_json).read_text())
        base_failures = [BaseFailureTrace(**item) for item in raw_bf]

    backend = CodexCLIBackend(
        model=args.model,
        allow_repo_tools=(args.mode in {"repo_explore", "base_aware"}),
        repo_cwd=Path(args.repo_cwd) if args.repo_cwd else None,
    )
    from .runtime import docker_runtime

    runtime = docker_runtime(args.runtime_image, args.repo_cwd, args.sg)
    runtime.base_aware = args.mode == "base_aware"
    runtime.interface_only = args.mode == "blackbox"
    backend.sg = args.sg
    if args.orchestration == "legacy_harness":
        harness = BlindCourtHarness(
            backend=backend, sandbox=runtime, max_rounds=args.max_rounds
        )
        result = harness.run(
            spec, initial_test_code=initial_code, base_failures=base_failures
        )
    else:
        agent = SpecGuidedAgent(
            backend=backend,
            mode=args.orchestration,
            blind_judge=backend,
            sandbox=runtime,
            ablation=args.ablation,
            max_steps=args.max_rounds,
        )
        result = agent.run(
            spec,
            initial_test_code=initial_code or "",
            base_failures=base_failures,
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ok = result.metrics.get(
        "submitted_cleanly", args.orchestration == "legacy_harness"
    ) and bool(result.acceptance_suite.strip())
    if ok:
        (out_dir / "test_acceptance.py").write_text(result.acceptance_suite)
    elif result.draft_suite:
        (out_dir / "draft.py").write_text(result.draft_suite)
    if result.exploratory_suite:
        (out_dir / "test_exploratory.py").write_text(result.exploratory_suite)
    (out_dir / "audit_report.json").write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(result.metrics, ensure_ascii=False))
    if not ok:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
