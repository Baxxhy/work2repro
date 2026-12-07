"""Run frozen blind requests without exposing scoring evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from random import Random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def dispatch(request):
    identifier = request["id"]
    destination = ROOT / "响应" / identifier
    destination.mkdir(parents=True)
    record = {"id": identifier, "status": "timeout"}
    with tempfile.TemporaryDirectory(prefix="blind-observation-input-") as location:
        output = Path(location) / "result.txt"
        command = [
            "codex", "exec", "--skip-git-repo-check", "--ignore-user-config", "--ephemeral",
            "--model", request["model"], "-s", "read-only",
            "-c", 'model_reasoning_effort="medium"', "-c", 'web_search="disabled"',
            "-c", "features.multi_agent=false", "-c", "features.apps=false",
            "--json", "-o", str(output), "-",
        ]
        try:
            process = subprocess.run(command, input=request["prompt"], cwd=location, text=True,
                                     capture_output=True, timeout=360)
        except subprocess.TimeoutExpired:
            pass
        else:
            events = [json.loads(line) for line in process.stdout.splitlines() if line.startswith("{")]
            tools = [
                item["item"]["type"] for item in events
                if item.get("item", {}).get("type") in ("command_execution", "web_search", "mcp_tool_call")
            ]
            record.update({
                "status": "captured" if process.returncode == 0 and not tools and output.exists() else "model_failed",
                "returncode": process.returncode, "tool_calls": tools,
                "usage": next((event.get("usage") for event in events if event.get("type") == "turn.completed"), None),
            })
            if output.exists() and not tools:
                (destination / "reply.txt").write_text(output.read_text())
    (destination / "status.json").write_text(json.dumps(record, ensure_ascii=False) + "\n")
    print(identifier, record["status"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    requests = json.loads((ROOT / "冻结请求-12-07.json").read_text())
    Random(20261207).shuffle(requests)
    (ROOT / "响应").mkdir(exist_ok=False)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for _ in pool.map(dispatch, requests):
            pass


if __name__ == "__main__":
    main()
