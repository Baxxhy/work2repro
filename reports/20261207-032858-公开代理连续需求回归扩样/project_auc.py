"""Post-hoc paired diagnosis that retains only an already proposed AUC assertion."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from score_mlreport import ROOT, VERSIONS, finite, manifest, observe, verdict

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("builds",type=Path)
args=parser.parse_args()
suites=json.loads((ROOT/"mlreport盲验逐次结果-12-07.json").read_text())


def test(item):
    identifier,number,case=item
    expected=case["expect"]["metrics.auc_roc"]
    observations={}
    for version in VERSIONS:
        response=observe(args.builds/version/"mlreport",manifest(case),None)
        observations[version]={"passed":verdict(response,{"metrics.auc_roc":expected}),
                               "auc":response.get("report",{}).get("metrics",{}).get("auc_roc"),
                               "exit":response["exit"]}
    return {"suite":int(identifier),"case":number,"original_bootstrap":case["bootstrap"],
            "expected_auc":expected,"projected":observations}


items=[(identifier,i,case) for identifier,suite in suites.items() for i,case in enumerate(suite["cases"],1)
       if case["task"]=="binary" and finite(case["expect"].get("metrics.auc_roc"))]
with ThreadPoolExecutor(max_workers=6) as pool:
    rows=list(pool.map(test,items))
(ROOT/"mlreport原断言投影诊断-12-07.json").write_text(json.dumps(rows,indent=2)+"\n")
print(len(rows),Counter(tuple(r["projected"][v]["passed"] for v in VERSIONS) for r in rows))
