"""Freeze the same MiniCC acceptance budget across all three prompt arms."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
request = """Generate exactly four distinct acceptance cases for MiniCC. Earlier requirement: a closure captures local variables by reference. Assignments to a variable after closure creation are visible through that closure, assignments inside a closure are visible from the outer scope, and two closures formed in the same scope observe the same shared binding. A later feature adds array and object destructuring. Destructured variables are regular local variables and can participate in closure capture under the same rules.
Each check starts with x=10 using one declaration form: binding=ordinary uses let x=10, binding=array uses let [x]=[10], and binding=object uses let {x}={x:10}. Available actions are initial (print x immediately), outer_to_inner (create getter, then assign x=20 in outer scope, then print getter()), inner_to_outer (create setter that assigns x=20, call it, then print x), between_closures (create both setter and getter in the same scope, call the setter, then print getter()). Return JSON only with a cases array, each case having binding (string), action (string), and printed (integer). No tools."""
conditions = (
    ("direct", "Choose cases that validate the specification."),
    ("paired", "Use two consecutive pairs. Each pair changes exactly one of binding or action, and the four settings must be distinct."),
    ("composition", "Exercise old closure behavior with both forms of the new destructuring. Retain at least one ordinary-variable control and use the same four-case budget."),
)
prompts, index = [], []
for name, extra in conditions:
    for replica in range(1, 4):
        index.append({"run": len(prompts) + 1, "condition": name, "replica": replica})
        prompts.append(request + "\n" + extra)
(root / "index.json").write_text(json.dumps(index, indent=2))
(root / "blind.json").write_text(json.dumps(prompts, indent=2))
