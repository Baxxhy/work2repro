"""Freeze matched repairs of all failing primary runs from the open-generation study."""
import json
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "20261207-022001-连续需求开放式验收"
ARMS = ("blind_repair", "current_feedback")
REPAIR = (
    "Review this initial suite and revise it to best check both the newly changed behavior and the "
    "behavior that must remain valid. Keep exactly four distinct tests. You can change inputs "
    "as well as assertions. Do not use tools. Return only the requested JSON."
)


def main():
    specifications = run_path(str(PRIOR / "prepare.py"))
    records = json.loads((PRIOR / "开放测试逐次执行-12-07.json").read_text())
    entries = []
    counts = {"false_reject": 0, "green_incomplete": 0}
    for suite in records:
        if suite["variant"] != "primary" or suite["status"] != "scored":
            continue
        if suite["green"] and suite["reject_recent"] and suite["reject_prior"] and suite["reject_scope"]:
            continue
        category = "green_incomplete" if suite["green"] else "false_reject"
        counts[category] += 1
        initial = [{"input": case["input"], "expect": case["expect"]} for case in suite["cases"]]
        public = [{"test": i, "observed": {"success": case["current"][0], "output": case["current"][1]}}
                  for i, case in enumerate(suite["cases"], 1)]
        common = (specifications["PROJECTS"][suite["task"]] + "\n" + specifications["COMMON"] + "\n"
                  + REPAIR + "\nInitial proposal:\n" + json.dumps({"cases": initial}))
        for arm in ARMS:
            add = ("\nActual output from the currently accepted release, for the original cases only:\n"
                   + json.dumps(public)) if arm == "current_feedback" else ""
            entries.append({"id": len(entries) + 1, "old_id": suite["id"], "model": suite["model"],
                            "task": suite["task"], "old_arm": suite["arm"], "arm": arm,
                            "category": category, "prompt": common + add})
    assert counts == {"false_reject": 11, "green_incomplete": 4}
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    main()
