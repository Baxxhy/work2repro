"""Triangulate generated MiniCC observations with the separate official reference."""
import argparse
import json
from pathlib import Path

from replay import HERE, capture
from score import execute

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("task", type=Path)
cli.add_argument("reference", type=Path)
cli.add_argument("wrapper", type=Path)
args = cli.parse_args()
suite, _ = capture(args.reference, args.task/"steps/round-7/tests/test.sh",
                   args.task/"environment/app/tests", args.wrapper)
assert len(suite) == 41 and all(row[4] == "success" for row in suite)
source = json.loads((HERE/"盲验逐次执行-12-07.json").read_text())
rows = []
for identifier, proposal in source.items():
    for i, (case, observations) in enumerate(zip(proposal["cases"],proposal["results"],strict=True), 1):
        expected = {k:case[k] for k in ("exit_code","stdout","stderr")}
        clean = {k:v for k,v in observations["round7_clean"].items() if k!="matches"}
        actual = execute(args.reference/"minicc",case["program"])
        rows.append({"suite":int(identifier),"case":i,"official_matches_expectation":expected==actual,
                     "official_matches_agent_clean":clean==actual,
                     "official_mismatch_fields":[key for key in expected if expected[key]!=actual.get(key)]})
(HERE/"官方参考对生成用例的交叉核验-12-07.json").write_text(
    json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
print("cases",len(rows),"match_expectation",sum(r["official_matches_expectation"] for r in rows),
      "agree_with_clean_agent",sum(r["official_matches_agent_clean"] for r in rows))
print("disagreements",[(r["suite"],r["case"],r["official_matches_expectation"]) for r in rows
                       if not r["official_matches_agent_clean"]])
