"""Re-evaluate the unchanged archived acceptance suites against the controls."""
from collections import Counter, defaultdict
import csv
import json

from controls import CONTROLS, ROOT, SOURCE, build, key


def accepts(actual, expected):
    return all(name in actual and key(actual[name]) == key(value) for name, value in expected.items())


def output(name, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (ROOT / name).open("w", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    tables = build()
    original = json.loads((SOURCE / "历史见证与逐条断言-12-07.json").read_text())
    results, details = [], []
    counts = defaultdict(Counter)
    for old in original:
        if not old.get("green"):
            continue
        project = old["task"]
        flags = dict.fromkeys(CONTROLS, False)
        for observation in old["observations"]:
            case = tables[project][key(observation["input"])]
            expected = observation["expect"]
            assert accepts(case["expected"], expected)
            rejected = {name: not accepts(case[name], expected) for name in CONTROLS}
            for name in CONTROLS:
                flags[name] |= rejected[name]
            details.append({"task": project, "suite": old["id"], "input": case["input"], "expect": expected,
                            "historical_input_class": observation["class"], **rejected})
        previous = old["detect_new"] and old["detect_retain"]
        metrics = {**flags, "pure_historical": previous,
                   "general_both": flags["new_general"] and flags["retain_general"],
                   "separate_paths_both": flags["new_separate_path"] and flags["retain_separate_path"]}
        results.append({**{k: old[k] for k in ("id", "model", "task", "arm", "replica")}, **metrics})
        for group in ((project, str(previous)), ("overall", str(previous))):
            counts[group]["suites"] += 1
            counts[group].update(metrics)
    summary = [{"task": project, "pure_witness_group": pure, **group}
               for (project, pure), group in sorted(counts.items())]
    output("单义务检出逐组统计-12-07.csv", summary)
    output("原套件校验-12-07.csv", results)
    (ROOT / "逐条断言对照判断-12-07.json").write_text(json.dumps(details, indent=2) + "\n")


if __name__ == "__main__":
    main()
