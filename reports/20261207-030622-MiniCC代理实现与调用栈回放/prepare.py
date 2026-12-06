"""Freeze blind MiniCC prompts with the seven public requirements and an equal test budget."""
from itertools import product
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
task = Path(sys.argv[1])
docs = "\n\n".join(f"Requirement iteration {stage}:\n" +
                     (task / f"steps/round-{stage}/instruction.md").read_text()
                     for stage in range(1,8))
request = """
The target MiniCC must satisfy the cumulative requirements above.
Do not call tools. Return exactly four distinct complete MiniCC programs as acceptance tests.
Use only this JSON structure: {"cases":[{"program":"print 1;","exit_code":0,"stdout":"1\n","stderr":""}]}.
The evaluator writes each program to a fresh .mini file and invokes the normal interpreter entry point.
The observations are the process exit code, stdout and stderr, including all line breaks.
Use the language features already supported by the provided MiniCC specifications. Keep each program short.
"""
conditions = {
    "direct":"Choose cases that best validate the current release as a whole.",
    "retention":"Use separate observable evidence for new iteration-7 features and for behavior promised by previous iterations that must remain intact.",
}
entries = []
for i,(model,condition,repeat) in enumerate(product(("gpt-6-luna","gpt-6.2-sol"), conditions, range(1,7)), 1):
    entries.append({"id":i,"model":model,"condition":condition,"replica":repeat,
                    "prompt":docs+"\n\n"+request+conditions[condition]})
(root/"prompts.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n")
