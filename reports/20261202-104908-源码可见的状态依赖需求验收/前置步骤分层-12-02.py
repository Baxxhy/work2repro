"""固定 160 个任务；从归档仓库根目录运行，输出可复算的描述性结果。"""
import json
import re
from collections import Counter
from pathlib import Path

def rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines()]

tasks = rows("data/test-generation-20261114/req2test-tasks.jsonl")
base = Path("results/test-generation-20261114/reports")
scores = {r["instance_id"]: r for r in rows(base / "req2test-per-task.jsonl")}
excluded = json.loads((base / "req2test-denominators-and-exclusions.json").read_text())["official_population"]["excluded"]
groups = Counter()
for t in tasks:
    key = t["instance_id"]
    if key in excluded:
        continue
    req = t["requirement"]
    count = 0
    for block in (req["feature"]["background"] or "", req["scenario"]["gherkin"]):
        given = False
        for line in block.splitlines():
            step = re.match(r"^\s*(Given|When|Then|And|But)\s", line)
            if step:
                kind = step[1]
                if kind in ("Given", "When", "Then"):
                    given = kind == "Given"
                count += int(given)
    group = min(2, count)
    score = scores[key]
    for project in ("ALL", t["project"]):
        groups[project, group, "n"] += 1
        groups[project, group, "pass"] += int(bool(score["passed"]))
print("project,explicit_given_steps_capped_2,n,passed")
for p,g in sorted({(p,g) for p,g,m in groups}):
    print(p,g,groups[p,g,"n"],groups[p,g,"pass"],sep=",")
