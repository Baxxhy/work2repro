import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
versions = json.loads((root / "versions.json").read_text())
reports = []
for path in sorted(root.glob("runs/*/baseline_output/local_codex_gpt-6-luna/*.json")):
    result = json.loads(path.read_text())
    assert result["model"] == "gpt-6-luna" and len(result["certificates"]) == 1
    sid, certificate = next(iter(result["certificates"].items()))
    key = result["instance_id"] + "/" + sid
    code = certificate["code"]
    assert code.strip()
    try:
        compile(code, "<certificate>", "exec")
        syntax_error = None
    except SyntaxError as exc:
        syntax_error = exc.msg
    reports.append(dict(spec=key, versions=versions[key], file=path.name,
                        code_sha256=hashlib.sha256(code.encode()).hexdigest(), syntax_error=syntax_error))
assert len(reports) == 9 and {entry["spec"] for entry in reports} == set(versions)
print(json.dumps(reports, indent=2))
