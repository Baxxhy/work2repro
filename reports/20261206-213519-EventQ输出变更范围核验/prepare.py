import json
from pathlib import Path

root = Path(__file__).resolve().parent
requirements = """Choose four distinct acceptance cases for EventQ. A valid login stream for one user is processed by timestamp. A new inactivity session starts when the gap from the preceding event is strictly greater than 120 seconds. The persisted open session index and each current event's audit session index always use this inactivity rule. A cold run begins at index 1. In a warm run the immediately preceding batch stored index 1 with its last event at t=-240; the first current event is t=0, so it starts index 2. The summary counts sessions of the current batch only, rather than reporting the absolute final index. Under policy gap count the inactivity sessions; under fixed-window count occupied windows of length 180 seconds, with t=0 aligned to a boundary; under hybrid start a new summary session on either kind of boundary between adjacent current events. Only the summary's session count can change with the selected policy. State and audit numbering still use the inactivity rule.
Allowed fields: timeline one of flat [0,60,110], window [0,120,180], gap_only [0,130,150], separate [0,130,190], coincident [0,60,360]; warm Boolean; policy one of gap, fixed-window, hybrid. For each case return six fields: timeline, warm, policy, summary_total (integer), open_index (integer), audit_indices (three integers ordered by event time). Return JSON only with a cases array. No tools."""
conditions = (
    ("direct", "Select cases that should validate the specification."),
    ("paired", "Use two consecutive pairs that each differ in exactly one input field, with all four settings distinct."),
    ("scope", "Include a situation in which enabling a new policy changes the summary count. Assert the state and audit indices from the inactivity rule even in that same situation. Also check the old default."),
)
index, prompts = [], []
for condition, instruction in conditions:
    for replica in range(1, 4):
        index.append({"run": len(prompts) + 1, "condition": condition, "replica": replica})
        prompts.append(requirements + "\n" + instruction)
(root / "index.json").write_text(json.dumps(index, indent=2))
(root / "blind.json").write_text(json.dumps(prompts, indent=2))
