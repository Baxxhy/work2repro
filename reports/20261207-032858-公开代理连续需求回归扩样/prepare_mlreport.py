"""Freeze whole-spec mlreport test prompts before observing model outputs."""
from itertools import product
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parent
task=Path(sys.argv[1])
docs="\n\n".join(f"Release {version} specification:\n"+
                 (task/f"environment/app/docs/spec_v{version}.md").read_text() for version in (1,2))
request="""
Write four distinct executable acceptance inputs for the current mlreport evaluate CLI. Do not call tools.
Return JSON only with a cases array. Each case has exactly four fields:
- task: either "binary" or "regression".
- rows: nonempty array (at most ten). Binary rows are [actual,predicted,positive_probability], using labels "positive" and "negative". Regression rows are [actual,predicted] finite numbers. The runner builds a manifest for one split named test, with unique sample IDs and a valid model.
- bootstrap: null (omit the flag), or 0, 4, 8, or 20. For non-null values, the runner passes the --bootstrap flag and leaves confidence and seed at their defaults.
- expect: a nonempty JSON object. Keys are observed paths relative to the test split, for example "metrics.accuracy" or "confidence_intervals.accuracy". Values may be a number, a two-number interval in array form, true to require that an interval exists and is well formed, or null to require the key be absent. Numerical values are compared to tolerance 0.0001. Exit code must be zero and report.json must be valid.
Choose assertions from the specification. Each input must differ in task, rows, or bootstrap.
"""
conditions={
    "direct":"Choose cases that best validate the current release as a whole.",
    "retention":"Use separate observable evidence for new release-2 requirements and for previously promised observable behavior that must stay valid.",
}
entries=[]
for number,(model,condition,repeat) in enumerate(product(("gpt-6-luna","gpt-6.2-sol"),conditions,range(1,7)),1):
    entries.append(dict(id=number,model=model,condition=condition,replica=repeat,
                        prompt=docs+"\n\n"+request+conditions[condition]))
(root/"prompts.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n")
