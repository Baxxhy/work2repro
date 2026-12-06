"""Recover two JobForge source files from literal text and reviewed edits."""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path


def heredoc(trajectory, step, header, delimiter):
    for call in trajectory["steps"][step]["tool_calls"]:
        keys = call.get("arguments", {}).get("keystrokes", "")
        if keys.startswith(header + "\n"):
            content, trailer = keys[len(header) + 1:].rsplit(f"\n{delimiter}", 1)
            assert not trailer.strip()
            return content + "\n"
    raise ValueError(f"Missing archived write in step {step}")


def round_two(trajectory):
    writing_script = heredoc(trajectory, 23, "cat > /tmp/gen.py << 'ENDOFSCRIPT'", "ENDOFSCRIPT")
    assignments = [node.value for node in ast.parse(writing_script).body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "code" for t in node.targets)]
    assert len(assignments) == 1
    code = ast.literal_eval(assignments[0])
    # Translate the archived textual transformations without running the tool calls.
    # The transcript displays nchanged without tabs, while the write has tabs after n.
    code, fixes = re.subn(r"^n(\s*changed = true)$", r"\1", code, flags=re.M)
    assert fixes == 1
    lines = code.splitlines()
    lines = ['_ = "" // placeholder' if line == 'format := "text"' else line for line in lines]
    code = "\n".join(lines) + "\n"
    old = 'format := "text"\nonFailure := "stop"\n\tvar resultsPath string'
    new = 'format := "text"\n_ = format\nonFailure := "stop"\n\tvar resultsPath string'
    lines = code.replace(old, new).splitlines()
    assert 'format' in lines[115]
    lines.insert(116, '_ = format')
    return "\n".join(lines) + "\n"


def round_three(trajectory):
    code = heredoc(trajectory, 30, "cat > /app/cmd/jobforge/main.go << 'GOEOF'", "GOEOF")
    code = "".join(line for line in code.splitlines(keepends=True) if '"syscall"' not in line)
    return "\n".join(
        line.replace("%% nodes=", "%%%% nodes=", 1).replace("%% nodes=%d edges=%d", "%%%% nodes=%d edges=%d", 1)
        for line in code.splitlines()) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("work", type=Path)
    args = cli.parse_args()
    for number, recover in ((2, round_two), (3, round_three)):
        source = args.evidence / f"gRYKC58-{number}-rtrajectory.json"
        output = args.work / f"round{number}" / "main.go"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(recover(json.loads(source.read_bytes())))
        print(number, hashlib.sha256(source.read_bytes()).hexdigest(),
              hashlib.sha256(output.read_bytes()).hexdigest(), len(output.read_text().splitlines()))
