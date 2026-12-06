"""Generate frozen acceptance-test proposals without application access."""

from concurrent.futures import ThreadPoolExecutor
import argparse
from functools import partial
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def generate(entry, model):
    identifier = entry["id"]
    raw = ROOT / model / f"raw-{identifier:02}.txt"
    print(f"start {identifier}", flush=True)
    with tempfile.TemporaryDirectory() as work:
        final = Path(work) / "output.txt"
        command = [
            "codex", "exec", "--skip-git-repo-check", "--ignore-user-config",
            "--ephemeral", "--model", model, "-s", "read-only",
            "-c", 'model_reasoning_effort="medium"', "-c", 'web_search="disabled"',
            "-c", "features.multi_agent=false", "-c", "features.apps=false",
            "--json", "-o", str(final), "-",
        ]
        try:
            completed = subprocess.run(command, input=entry["prompt"], text=True, cwd=work,
                                       capture_output=True, timeout=600)
            events = [json.loads(line) for line in completed.stdout.splitlines() if line.startswith("{")]
            used_tools = any(item.get("item", {}).get("type") in (
                "command_execution", "web_search", "mcp_tool_call") for item in events)
            status = {"id": identifier, "model": model, "exit": completed.returncode, "used_tools": used_tools,
                      "usage": next((event.get("usage") for event in events
                                     if event.get("type") == "turn.completed"), None)}
            if final.exists() and completed.returncode == 0 and not used_tools:
                raw.write_text(final.read_text())
                status["captured"] = True
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            status = {"id": identifier, "error": type(error).__name__}
    (ROOT / model / f"status-{identifier:02}.json").write_text(json.dumps(status) + "\n")
    print(f"done {identifier} {status.get('captured', False)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="gpt-6-luna")
    args = parser.parse_args()
    (ROOT / args.model).mkdir(exist_ok=True)
    entries = json.loads((ROOT / "prompts.json").read_text())
    entries = [entry for entry in entries if entry["model"] == args.model]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(partial(generate, model=args.model), entries))
