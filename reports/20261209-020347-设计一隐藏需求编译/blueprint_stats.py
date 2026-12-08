"""Count compiled obligations and compiler token usage without printing task text."""
from collections import Counter
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "plans"
by_project = {}
usage = Counter()
for path in sorted(root.glob("*/blueprint.json")):
    try:
        blueprint = json.loads(path.read_text())
        calls = json.loads(path.with_name("usage.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        continue
    project = path.parent.name.split(".",1)[0]
    stats = by_project.setdefault(project,Counter())
    stats["blueprints"] += 1
    for k, values in blueprint.items():
        stats[k] += len(values)
        stats[f"{k}_nonempty"] += bool(values)
    for call in calls:
        if call:
            usage.update(call)
totals = Counter()
for stats in by_project.values():
    totals.update(stats)
print(json.dumps(dict(totals=totals, by_project=by_project, compiler_tokens=usage),indent=2))
