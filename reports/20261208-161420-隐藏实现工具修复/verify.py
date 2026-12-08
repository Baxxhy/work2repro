import collections
import json
from pathlib import Path

def read_trace(directory):
    files = list(Path(directory).glob("*.trace.jsonl"))
    assert len(files) == 1
    return [event["item"] for line in files[0].read_text().splitlines()
            if (event := json.loads(line)).get("type") == "item.completed"]

prior = read_trace("before")
after = read_trace("audit")
denials = [item for item in prior if "MCP tool call requires approval" in str(item.get("error"))]
assert denials
calls = [item for item in after if item["type"] == "mcp_tool_call"]
assert calls and all(item.get("server") == "masked" and item.get("tool") == "project_shell" for item in calls)
assert any(item.get("result") and not item.get("error") for item in calls)
prompt = next(Path("audit").glob("*.prompt.txt"))
assert prompt.read_bytes() == (Path("before") / prompt.name).read_bytes()
results = list(Path("output/runs").glob("*/baseline_output/local_codex_gpt-6-luna/*.json"))
assert len(results) == 1
data = json.loads(results[0].read_text())
assert data["model"] == "gpt-6-luna" and set(data["certificates"]) == {"S17"}
assert data["certificates"]["S17"]["code"].strip()
print(json.dumps(dict(model=data["model"], instance=data["instance_id"], spec="S17",
                      before_approval_denials=len(denials), after_calls=len(calls),
                      after_approval_denials=sum("requires approval" in str(i.get("error")) for i in calls),
                      identical_prompts=True, delivered=True), indent=2))
