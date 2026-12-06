"""Freeze matched blind prompts with and without a syntax-only output card."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAV = "20261206-225114-连续需求验收研究定题"
EVENT = "20261206-213519-EventQ输出变更范围核验"

CARDS = {
    "navidrome": """JSON shape reminder. These are separate syntax examples, not a workflow or expected behavior. The top-level shape is {"steps":[...]}. Every array item is exactly one JSON object. Operation names go directly under op unless invoking a listed application call. Examples: {"op":"start","version":"old"}, {"op":"scan"}, {"op":"create_library","save":"example"}, {"op":"move"}, {"op":"call","name":"getMusicFolders","params":{},"save":"folders"}, {"op":"assert","expr":"unrelated.value","expected":0}. For a parameter reference, close the reference object and params object separately. A binding outside a filter can be used as a separate assertion expected value. Validate your JSON, supported op names and 40-step budget before responding.""",
    "eventq": """JSON shape reminder. The top-level shape is {"cases":[...]}. For each item use {"timeline": T, "warm": W, "policy": P, "summary_total": N, "open_index": I, "audit_indices": [A, B, C]} with actual JSON values substituted for the placeholders. Do not quote integers or Booleans. Validate your JSON, allowed field names, array lengths and distinct case keys before responding.""",
}


def main():
    cases = []
    for task, directory in (("navidrome", NAV), ("eventq", EVENT)):
        prompt = json.loads((ROOT.parent / directory / "blind.json").read_text())[0]
        for replica in range(1, 4):
            for arm in ("plain", "card"):
                cases.append({"id": len(cases) + 1, "task": task, "replica": replica, "arm": arm,
                              "prompt": prompt + ("\n\n" + CARDS[task] if arm == "card" else "")})
    (ROOT / "prompts.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
