"""Summarize paired workflow and old-obligation failures with fixed denominators."""
import ast
from collections import Counter, defaultdict
import hashlib
import json

from evaluate import ROOT, TASKS, symbol_source


def analyze(primary, typed):
    blocks = defaultdict(dict)
    failures = []
    patches = defaultdict(set)
    for row, audit in zip(primary, typed, strict=True):
        assert row["id"] == audit["id"]
        blocks[(row["project"], row["model"], row["repeat"])][row["arm"]] = row
        if "problem" in row:
            continue
        task = TASKS[row["project"]]
        raw = (ROOT / row["model"] / f"raw-{row['id']:02}.txt").read_text()
        patch = ast.dump(ast.parse(symbol_source(raw, task)), include_attributes=False)
        patches[(row["project"], row["model"], row["arm"])].add(hashlib.sha256(patch.encode()).hexdigest())
        if row["new_pass"] and not row["old_pass"]:
            failures.append(dict(
                id=row["id"], project=row["project"], model=row["model"], arm=row["arm"],
                old_checks=[dict(check=name, observed=row["old"][name]) for name in row["old_failed"]],
            ))
    paired = []
    for grouping in ("all", *TASKS, "gpt-6-luna", "gpt-6.2-sol"):
        selected = [arms for key, arms in blocks.items() if grouping == "all" or grouping in key]
        for metric in ("new_pass", "both"):
            comparison = Counter()
            for sides in selected:
                values = []
                for arm in ("standard", "preservation"):
                    row = sides[arm]
                    values.append(row.get("new_pass", False) and
                                  (metric == "new_pass" or row.get("old_pass", False)))
                comparison[tuple(values)] += 1
            paired.append(dict(group=grouping, metric=metric, n=len(selected), standard_only=comparison[True, False],
                               preservation_only=comparison[False, True], both=comparison[True, True],
                               neither=comparison[False, False]))
    type_disagreements = [
        dict(id=a["id"], project=a["project"], arm=a["arm"], old_fields=b.get("old_failed", []),
             new_fields=b.get("new_failed", []))
        for a, b in zip(primary, typed, strict=True) if (
            a.get("old_failed") != b.get("old_failed") or a.get("new_failed") != b.get("new_failed")
        )
    ]
    return dict(paired=paired, regressions=failures, typed_disagreements=type_disagreements,
                distinct_ast_per_cell={"|".join(k): len(v) for k, v in patches.items()})


if __name__ == "__main__":
    primary = json.loads((ROOT / "代理逐次验收原始观察-12-07.json").read_text())
    typed = json.loads((ROOT / "代理逐次验收原始观察-类型复核-12-07.json").read_text())
    data = analyze(primary, typed)
    (ROOT / "配对计分与误差归因-12-07.json").write_text(json.dumps(data, indent=2) + "\n")
    for key in ("regressions", "typed_disagreements", "distinct_ast_per_cell"):
        print(key, data[key])
    print([x for x in data["paired"] if x["group"] == "all"])
