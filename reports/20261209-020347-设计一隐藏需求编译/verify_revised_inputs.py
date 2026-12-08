"""Check that revised blueprints quote their own requirement and that masks match."""
import json
from pathlib import Path
import sys

first, revised = map(Path,sys.argv[1:])
def read(path):
    return json.loads(path.read_text())
checks = {"plans_checked": 0, "deterministic_rules_with_source": 0, "same_compiler_input": 0,
          "same_generation_environment": 0}
for p in (revised/"plans").glob("*/blueprint.json"):
    instance = p.parent.name
    data = read(p.with_name("input.json"))
    requirement = data["requirement"]
    spans = list(data["numbered_requirement_spans"].values())
    assert all(s in requirement for s in spans)
    rules = read(p)["deterministic_rules"]
    assert all(r["source_excerpt"] in spans for r in rules)
    checks["deterministic_rules_with_source"] += len(rules)
    old = read(first/"plans"/instance/"input.json")
    assert all(data[k]==old[k] for k in ("requirement","target_signatures")), instance
    checks["same_compiler_input"] += 1
    base_audit = first/"audit"/f"{instance}.json"
    if not base_audit.exists():
        base_audit = first.with_name(first.name+"-generation-retry")/"audit"/base_audit.name
    base = read(base_audit)
    trial = read(revised/"audit"/f"{instance}.json")
    assert all(trial[k]==base[k] for k in ("image","model","max_steps","prompt_sha256")), instance
    checks["same_generation_environment"] += 1
    checks["plans_checked"] += 1
assert checks["plans_checked"] > 0
print(json.dumps(checks,indent=2))
