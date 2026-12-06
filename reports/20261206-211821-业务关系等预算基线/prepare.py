import json
from pathlib import Path

root = Path(__file__).resolve().parent
tasks = json.loads((root / "tasks.json").read_text())
prompts, index = [], []
tail = "Return JSON only as {\"cases\": [EXAMPLE]}, replacing the example with four cases. Replace the expected placeholder with the actual outcome. No tools."
for name, task in tasks.items():
    contexts = [
        ("direct", "Choose any four distinct configurations giving effective acceptance checks of this requirement."),
        ("paired", "Choose four distinct configurations as two consecutive pairs. Within each pair change exactly one setting and keep the others fixed. Use the given rule and choose the common state so a wrong interpretation of the selected setting could give a different observation. The expected outcome can legitimately stay the same when the rule says it must."),
    ]
    for arm, instruction in contexts:
        prompt = "\n".join([
            task["requirement"],
            "Available settings: " + json.dumps(task["axes"]),
            "Expected output per test: " + task["expected"],
            instruction,
            tail.replace("EXAMPLE", json.dumps(task["shape"])),
        ])
        for replicate in range(1, 4):
            prompts.append(prompt)
            index.append({"run": len(prompts), "task": name, "arm": arm, "replicate": replicate})
(root / "blind.json").write_text(json.dumps(prompts, indent=2))
(root / "index.json").write_text(json.dumps(index, indent=2))
