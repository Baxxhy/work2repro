"""Prepare equal-budget prompts directly from the workflow scheduler requirements."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
specification = """Generate four distinct acceptance cases for a workflow CLI. Earlier requirement: at most --max-parallel steps can run at once. Steps become ready only after their dependencies complete. A later requirement adds a workflow-wide CPU pool and per-step reservations. Each step reserves one CPU slot while running, returning it when finished. A scheduler launches ready steps in lexical order while they fit into free CPU and there is a free parallel slot. If neither limit blocks a ready step, it launches without waiting.
The caller supplies a workflow of three steps a,b,c, each simulating identical short work with no retries. If dependent=true, c depends on both a and b; otherwise all three steps are independent. For each test, choose max_parallel equal to 1 or 3, cpu equal to 1 or 3, and dependent true or false. Give the peak number of concurrent in-flight steps that the event log should show. Use no tools or implementation knowledge. Return JSON only with cases containing max_parallel (integer), cpu (integer), dependent (Boolean) and expected_peak (integer). Exactly four distinct settings."""
conditions = (
    ("direct", "Choose informative scenarios."),
    ("paired", "Pick four distinct settings as two consecutive pairs. Each pair differs in exactly one input dimension, with the other two held fixed. Use the specification to choose meaningful backgrounds for those changes."),
    ("constraints", "Make sure one test checks an input where the parallel limit is more restrictive than CPU availability, and another checks an input where CPU availability is more restrictive than the parallel limit. Also exercise dependency constraints. Keep the same four-example budget."),
)
index = []
prompts = []
for arm, addendum in conditions:
    for replica in range(1, 4):
        index.append(dict(run=len(prompts)+1, arm=arm, replica=replica))
        prompts.append(specification + "\n" + addendum)
(root / "index.json").write_text(json.dumps(index, indent=2))
(root / "blind.json").write_text(json.dumps(prompts, indent=2))
