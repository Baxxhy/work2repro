"""Freeze matched prompts before observing generated tests."""
import itertools
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
task = Path(sys.argv[1])
documents = []
for stage in (1, 2, 3):
    document = (task / f"steps/round-{stage}/instruction.md").read_text()
    documents.append(f"Specification for release {stage}:\n" + document)
common = "\n\n".join(documents)
request = """The target must satisfy all three requirements above. Propose exactly four small acceptance cases.
Do not call tools. Return only a JSON object with a cases array.
Each case is {"op":"graph|mermaid|plan|run","jobs":[{"name":"a","deps":[]}],"expected":{}};
op must be one of graph (default DOT), mermaid (graph --format mermaid), plan (default text), run (default stop, --results given).
The runner supplies each job with command 'echo <name>' in a fresh directory. Job names must match [a-z][a-z0-9]{0,7}, up to four per case. All cases must be valid acyclic input. Check stdout exactly for graph, mermaid and plan with expected={"stdout":"..."}.
For run, use expected containing either or both of "top_keys" (exact ordered string array) and "json" (a nonempty subset of top-level member/value pairs checked by JSON value equality).
Do not use code fences. The runner checks exit code zero and requires the results file for run.
"""
conditions = {
    "direct": "Choose cases that best validate the current release as a whole.",
    "retention": "Use separate observable evidence for the new release-3 behavior and for behaviors that earlier releases already promised and this release must preserve.",
}
entries = []
for index, (model, condition, replica) in enumerate(itertools.product(
        ("gpt-6-luna", "gpt-6.2-sol"), conditions, range(1, 7)), 1):
    entries.append({"id": index, "model": model, "condition": condition, "replica": replica,
                    "prompt": common + "\n\n" + request + conditions[condition]})
(root / "prompts.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
