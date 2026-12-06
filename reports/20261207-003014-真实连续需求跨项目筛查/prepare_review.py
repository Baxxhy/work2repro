"""Prepare matched review with or without correct-version observations."""

import json

from make_prompts import ARMS, COMMON, DJANGO, ROOT
from score import load, tables


def main():
    native = tables()
    prompts = []
    for spec in load("prompts.json"):
        if spec["arm"] != "direct":
            continue
        raw = (ROOT / "raw" / f"raw-{spec['id']:02}.txt").read_text()
        fields, table = native[spec["task"]]
        cases = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())["cases"]
        observations = []
        for case in cases:
            inputs = {field: case[field] for field in fields}
            outcome = table[tuple(inputs.values())][0]
            observations.append({"inputs": inputs, "observed": outcome})
        common = (spec["prompt"] + "\n\nReview this initial proposal. It may have incorrect expectations or insufficient scenarios. "
                  "Return a revised suite under the same constraints.\n" + raw)
        for arm in ("review", "reference_feedback"):
            extra = ("\n\nActual observations from only the cases in the original proposal, all on the correct "
                     "current implementation:\n" + json.dumps(observations)) if arm == "reference_feedback" else ""
            prompts.append({**{name: spec[name] for name in ("task", "replica")}, "source_id": spec["id"],
                            "id": 31 + len(prompts), "arm": arm, "prompt": common + extra})
    for replica in range(1, 4):
        for arm, instruction in ARMS.items():
            prompts.append({"id": 31 + len(prompts), "task": "django_window", "replica": replica, "arm": arm,
                            "prompt": f"{DJANGO}\n\n{COMMON}\n\n{instruction}"})
    (ROOT / "review-prompts.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
