"""Run frozen prompts locally on the model host and keep completed predictions across retries."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent
prompts = json.loads((root / "blind.json").read_text())


def generate(index):
    name = f"{index + 1:02}"
    pred = root / f"pred-{name}.json"
    if pred.exists():
        return name, True
    print(f"starting {name}", flush=True)
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "result"
        args = [
            "/root/.local/bin/codex", "exec", "--skip-git-repo-check", "--ignore-user-config",
            "--ignore-rules", "--ephemeral", "--model", "gpt-6-luna", "-s", "read-only",
            "-c", 'model_reasoning_effort="medium"', "-c", 'web_search="disabled"',
            "-c", "features.multi_agent=false", "-c", "features.apps=false",
            "--json", "-o", str(output), "-",
        ]
        try:
            result = subprocess.run(args, input=prompts[index], capture_output=True, cwd=directory,
                                    text=True, timeout=1200)
            events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
            if result.returncode:
                (root / f"failure-{name}.txt").write_text(result.stdout + result.stderr)
                print(f"failed {name}: codex exit {result.returncode}", flush=True)
                return name, False
            assert not any(event.get("item", {}).get("type") in
                           ("command_execution", "web_search", "mcp_tool_call") for event in events)
            raw = output.read_text()
            (root / f"raw-{name}.txt").write_text(raw)
            payload, _ = json.JSONDecoder().raw_decode(raw[raw.index("{"):])
            assert isinstance(payload["cases"], list)
            pred.write_text(json.dumps(payload, indent=2))
            return name, True
        except (AssertionError, KeyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
            print(f"failed {name}: {type(error).__name__}", flush=True)
            return name, False


with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(generate, range(len(prompts))))
print("completed", sum(ok for _, ok in results), "of", len(results), flush=True)
