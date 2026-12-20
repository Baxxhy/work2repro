#!/usr/bin/env python3
"""Zero-leakage 8-task pilot verification of SpecDuel on TestExplora Lite.

Inputs: ONLY the original black-box prompt.txt per task (same as baseline).
Model: gpt-6-luna via codex exec (tool-free, read-only, ephemeral).
Evaluation: official local engine4.evaluate() against real Base & Head containers.
"""
import ast
import concurrent.futures as cf
import csv
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

BASE = Path("/root/Baxxhy/work2/benchmarks/testexplora-local")
OUT_DIR = Path(__file__).resolve().parent / "pilot_runs"
MODEL = "gpt-6-luna"

TASKS = [
    # First 4 unique-repo Dirty-Flip (ff-only, err=0, pf=0)
    "0001-000",  # davidaurelio/hashids-python
    "0008-000",  # vi3k6i5/flashtext
    "0034-000",  # cookiecutter/cookiecutter
    "0059-000",  # konradhalas/dacite
    # First 4 unique-repo Clean-No-Flip
    "0170-000",  # pydoit/doit
    "0253-000",  # carpedm20/emoji
    "0394-000",  # pemistahl/lingua-py
    "0395-001",  # requests-cache/requests-cache
]

STAGE1_SYS = """You are Stage 1 (Behavioral Contract & Spec-Mutant Compiler) of SpecDuel.
Given ONLY the black-box API entry points and documentation below, produce a concise JSON object with four keys:
1. "grounded_api": list of exact documented import paths, class/function names, parameter names, and documented return types. Never invent undocumented internal modules or mock paths.
2. "clauses": list of 4-8 atomic, explicitly documented behavioral obligations (each with id "C1".., "rule", and "observable").
3. "dof": list of 3-6 Allowed Degrees of Freedom (aspects NOT strictly specified by the documentation—such as exact exception message text, behavior on undocumented invalid types like None if not specified, exact dict key order, optional whitespace/formatting, or internal helper names). Tests MUST NOT over-constrain these.
4. "spec_mutants": list of 5-8 concrete, plausible semantic specification-mutant hypotheses (each with id "M1".., "operator" in ["Boundary-Shift","Edge-Drop","Default-Flip","Relation-Break","Header-or-Param-Parsing","Prefix-or-Empty-Edge"], "buggy_behavior", and "distinguishing_input_idea"). Focus on subtle bugs that still pass naive happy-path tests even with high line coverage (e.g., leading/trailing special tokens, header parameters like charset, default argument omission, boundary off-by-one, case/unicode/empty edge cases, nested structures).
Return ONLY valid JSON without markdown fences."""

STAGE2_SYS = """You are Stage 2 (Adversarial Dual-Proxy Test Synthesizer) of SpecDuel.
Given the original TestExplora prompt AND the Stage 1 Behavioral Contract JSON:
Write a clean, self-contained pytest module that:
1. Uses ONLY the exact documented imports, public APIs, and signatures in "grounded_api". Never monkeypatch undocumented internal paths or assume undocumented dependencies.
2. Includes 8-14 focused pytest test functions (test_...) covering both core documented clauses AND concrete distinguishing inputs for the "spec_mutants" (tag each test with a short comment `# kills M...` or `# checks C...`).
3. Strictly respects "dof": NEVER assert undocumented behavior for unspecified invalid inputs, NEVER assert exact error message strings unless documented, and prefer behavioral/relational/round-trip/invariant assertions over brittle hand-computed exact formatting.
4. Double-check every manual expected value (lengths, counts, round-trips) so there are ZERO arithmetic or expectation errors.
Return ONLY valid Python pytest code without markdown fences."""

STAGE3_SYS = """You are Stage 3 (Independent Dual-Proxy Soundness & Discriminability Critic) of SpecDuel.
You simulate TWO diverse specification-compliant implementations (P+_1 and P+_2) that BOTH satisfy the documentation but differ along the Allowed Degrees of Freedom ("dof").
Audit EVERY test function in the candidate pytest module against the documentation and "dof":
1. SOUNDNESS CHECK: Would ANY compliant implementation (P+_1 or P+_2) fail this test? Look specifically for:
   - Undocumented assumptions about invalid inputs (e.g., assuming None returns '' instead of raising TypeError, or assuming specific exception subclass when doc doesn't specify one).
   - Over-constrained exact string/format/identity checks (e.g., `is False` when truthiness/falsy object is allowed, or exact error message text).
   - Undocumented internal imports, private attributes, or monkeypatch target paths.
   - Arithmetic / hand-calculation / mock setup bugs.
   - Tests that depend on external network, missing files, or non-deterministic state.
   Fix any such test to assert ONLY what the documentation guarantees, OR remove the test if it tests purely undocumented behavior.
2. DISCRIMINABILITY CHECK: Preserve (and sharpen if weak) all sound tests that kill subtle spec-mutants (edge cases, boundary values, default-arg behavior, special characters/prefixes, header/parameter parsing, relational invariants).
Return ONLY the final cleaned, valid Python pytest module without markdown fences."""


def strip_fences(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^```(?:json|py|python)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    return s.strip()


def call_codex(prompt: str, validator, stage_name: str, task_dir: Path):
    cache = task_dir / f"{stage_name}.json"
    if cache.is_file():
        saved = json.loads(cache.read_text())
        return validator(saved["answer"]), saved["meta"]

    last_err = ""
    history = []
    for trial in range(3):
        with tempfile.TemporaryDirectory(prefix="specduel-") as td:
            out_file = Path(td) / "answer.txt"
            cmd = [
                "codex", "exec", "--ephemeral", "--skip-git-repo-check",
                "--ignore-user-config", "-s", "read-only",
                "-m", MODEL,
                "-c", 'model_reasoning_effort="medium"',
                "-c", 'web_search="disabled"',
                "--disable", "shell_tool",
                "--disable", "unified_exec",
                "--disable", "plugins",
                "--disable", "multi_agent",
                "-o", str(out_file), "-",
            ]
            t0 = time.time()
            full_prompt = prompt + (f"\n\nPrevious output failed validation ({last_err}). Fix and return ONLY the requested format." if last_err else "")
            p = sp.run(cmd, cwd=td, input=full_prompt, text=True, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=270)
            dt = round(time.time() - t0, 1)
            usage = re.findall(r"tokens used\s*([0-9,]+)", p.stdout)
            history.append({"trial": trial, "sec": dt, "tokens": usage[-1] if usage else "", "rc": p.returncode})
            if p.returncode != 0 or not out_file.exists():
                last_err = f"cli rc={p.returncode}"
                time.sleep(2 * (trial + 1))
                continue
            ans = strip_fences(out_file.read_text())
            try:
                parsed = validator(ans)
                meta = {"model": MODEL, "history": history}
                cache.write_text(json.dumps({"answer": ans, "meta": meta}, ensure_ascii=False, indent=2))
                return parsed, meta
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)[:150]}"
    raise RuntimeError(f"{stage_name} failed after 3 trials: {last_err}")


def validate_json(s: str):
    obj = json.loads(s)
    for k in ("grounded_api", "clauses", "dof", "spec_mutants"):
        if k not in obj:
            raise ValueError(f"missing key {k}")
    return obj


def validate_py(s: str):
    tree = ast.parse(s)
    compile(tree, "test_generated.py", "exec")
    tests = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    if len(tests) < 3:
        raise ValueError(f"too few test functions: {len(tests)}")
    return s + "\n"


def generate_one(task_id: str, merged_by_id: dict):
    r = merged_by_id[task_id]
    src_dir = BASE / Path(r["path"]).parent
    prompt_txt = (src_dir / "prompt.txt").read_text()
    tdir = OUT_DIR / task_id
    tdir.mkdir(parents=True, exist_ok=True)

    # Copy evaluation metadata (NO code/logs leaked to model!)
    for fn in ("meta.json", "mounts.json", "settings.json"):
        if (src_dir / fn).exists():
            shutil.copyfile(src_dir / fn, tdir / fn)
    if not (src_dir / "mounts.json").exists():
        dep_dir = Path("/root/lby-docker/testexplora-local-deps") / task_id
        mounts = [str(dep_dir)] if dep_dir.is_dir() else []
        (tdir / "mounts.json").write_text(json.dumps(mounts) + "\n")

    # Stage 1: Contract & Spec-Mutant Compilation
    p1 = f"{STAGE1_SYS}\n\n=== BLACK-BOX PROMPT ===\n{prompt_txt}"
    contract, m1 = call_codex(p1, validate_json, "stage1_contract", tdir)

    # Stage 2: Adversarial Dual-Proxy Test Synthesis
    p2 = (
        f"{STAGE2_SYS}\n\n=== BLACK-BOX PROMPT ===\n{prompt_txt}"
        f"\n\n=== STAGE 1 CONTRACT & SPEC-MUTANTS ===\n{json.dumps(contract, ensure_ascii=False, indent=2)}"
    )
    draft_code, m2 = call_codex(p2, validate_py, "stage2_draft", tdir)

    # Stage 3: Independent Dual-Proxy Soundness & Discriminability Critic
    p3 = (
        f"{STAGE3_SYS}\n\n=== BLACK-BOX PROMPT ===\n{prompt_txt}"
        f"\n\n=== STAGE 1 CONTRACT & DOF ===\n{json.dumps(contract, ensure_ascii=False, indent=2)}"
        f"\n\n=== CANDIDATE PYTEST MODULE ===\n{draft_code}"
    )
    final_code, m3 = call_codex(p3, validate_py, "stage3_final", tdir)
    (tdir / "test_generated.py").write_text(final_code)
    print(f"[GEN DONE] {task_id} ({r['repo']})", flush=True)
    return task_id


def summarize_score(s: dict):
    if not s or "base" not in s or "head" not in s:
        return dict(n=0, pp=0, ff=0, fp=0, pf=0, head_fail=0, head_clean=False, flip=False, clean_flip=False)
    o = Counter(s["base"][k][0] + v[0] for k, v in s["head"].items() if k in s["base"])
    head_fail = sum(1 for v in s["head"].values() if not str(v).startswith("p"))
    head_clean = (len(s["head"]) > 0 and head_fail == 0)
    flip = o["fp"] > 0
    return dict(
        n=len(s["head"]),
        pp=o["pp"],
        ff=o["ff"],
        fp=o["fp"],
        pf=o["pf"],
        head_fail=head_fail,
        head_clean=head_clean,
        flip=flip,
        clean_flip=(head_clean and flip),
    )


def main():
    os.environ["DOCKER_HOST"] = "unix:///run/mutate-docker.sock"
    merged = json.load(open(BASE / "lite517/merged.json"))
    by_id = {r["task"]: r for r in merged}

    print(f"Starting SpecDuel 8-task pilot generation ({len(TASKS)} tasks)...", flush=True)
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(generate_one, tid, by_id) for tid in TASKS]
        for f in cf.as_completed(futs):
            f.result()

    # Now evaluate all 8 inside Docker via engine4.evaluate
    sys.path.insert(0, str(BASE))
    sys.path.insert(0, str(BASE / "fix4"))
    os.chdir(BASE)
    from engine4 import evaluate, save

    print("Evaluating all 8 tasks via engine4.evaluate (Base & Head Docker)...", flush=True)
    results = []

    def eval_one(tid):
        tdir = OUT_DIR / tid
        sc_path = tdir / "score.json"
        if sc_path.is_file():
            sc = json.loads(sc_path.read_text())
        else:
            try:
                sc = evaluate(tdir)
                save(sc_path, sc)
            except Exception as e:
                print(f"[EVAL ERR] {tid}: {e}", flush=True)
                sc = {}
        b_stat = summarize_score(by_id[tid]["score"])
        n_stat = summarize_score(sc)
        row = {
            "task": tid,
            "repo": by_id[tid]["repo"],
            "bucket": "Dirty-Flip" if b_stat["flip"] else "Clean-No-Flip",
            "base_n": b_stat["n"],
            "base_ff": b_stat["ff"],
            "base_fp": b_stat["fp"],
            "base_head_fail": b_stat["head_fail"],
            "base_clean_flip": int(b_stat["clean_flip"]),
            "sd_n": n_stat["n"],
            "sd_pp": n_stat["pp"],
            "sd_ff": n_stat["ff"],
            "sd_fp": n_stat["fp"],
            "sd_pf": n_stat["pf"],
            "sd_head_fail": n_stat["head_fail"],
            "sd_head_clean": int(n_stat["head_clean"]),
            "sd_flip": int(n_stat["flip"]),
            "sd_clean_flip": int(n_stat["clean_flip"]),
        }
        print(
            f"[EVAL] {tid} ({row['repo']}): "
            f"Baseline(n={row['base_n']}, hf={row['base_head_fail']}, fp={row['base_fp']}, CF={row['base_clean_flip']}) -> "
            f"SpecDuel(n={row['sd_n']}, hf={row['sd_head_fail']}, fp={row['sd_fp']}, CF={row['sd_clean_flip']})",
            flush=True,
        )
        return row

    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(eval_one, TASKS))

    csv_path = OUT_DIR.parent / "小样验证结果-12-20.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f"\nSaved pilot results to {csv_path}", flush=True)


if __name__ == "__main__":
    main()
