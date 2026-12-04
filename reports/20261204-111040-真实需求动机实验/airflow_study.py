"""Direct test generation; scoring compares explicit terminal-state contracts."""
import itertools, json, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import study
P=Path(__file__).resolve().parent
study.spec={
    "ONE_SUCCESS":"A task becomes eligible when at least one upstream task succeeds.",
    "ALL_SKIPPED":"A task becomes eligible when all upstream tasks are skipped.",
    "NONE_FAILED_MIN_ONE_SUCCESS":"A task becomes eligible when no upstream task failed or was marked upstream_failed, and at least one succeeded."}
study.common="""Create table-driven acceptance tests for the following Apache Airflow 2.10.5 trigger rule. Assume at least one directly upstream task, all in terminal states. Return only a JSON array, up to six independently executable cases; each case is an object containing states (list using success, skipped, failed, upstream_failed) and eligible (boolean). No tools."""
def predicates(states):
    return dict(ONE_SUCCESS="success" in states,ALL_SKIPPED=all(s=="skipped" for s in states),NONE_FAILED_MIN_ONE_SUCCESS="success" in states and all(s in ("success","skipped") for s in states),NONE_FAILED=all(s in ("skipped","success") for s in states),ALL_SUCCESS=all(s=="success" for s in states),ONE_SKIPPED="skipped" in states,IGNORE_INDIRECT_FAILURE="success" in states and "failed" not in states,IGNORE_DIRECT_FAILURE="success" in states and "upstream_failed" not in states)
def score():
    faults={"ONE_SUCCESS":["ALL_SUCCESS","NONE_FAILED_MIN_ONE_SUCCESS","NONE_FAILED"],"ALL_SKIPPED":["ONE_SKIPPED","NONE_FAILED","ALL_SUCCESS"],"NONE_FAILED_MIN_ONE_SUCCESS":["NONE_FAILED","IGNORE_INDIRECT_FAILURE","IGNORE_DIRECT_FAILURE","ONE_SUCCESS","ALL_SUCCESS"]}
    result=[]
    for p in study.spec:
        for n in (1,2):
            raw=(P/f"{p}-{n}.json").read_text().strip()
            if raw.startswith("```"):raw="\n".join(raw.splitlines()[1:-1])
            cases=json.loads(raw)
            assert 0<len(cases)<=6 and all(type(c["eligible"]) is bool and c["states"] and set(c["states"]) <= {"success","failed","skipped","upstream_failed"} for c in cases)
            ok=[c for c in cases if predicates(c["states"])[p]==c["eligible"]]
            missed=[f for f in faults[p] if all(predicates(c["states"])[f]==c["eligible"] for c in ok)]
            result.append(dict(policy=p,repeat=n,cases=len(cases),correct=len(ok),missed=missed,total=len(faults[p])))
    (P/"airflow-scores.json").write_text(json.dumps(result,indent=2))
    print(result)
if __name__=="__main__":
    if sys.argv[1]=="run":
        with ThreadPoolExecutor(2) as ex:list(ex.map(study.generate,[(p,n) for n in (1,2) for p in study.spec]))
    else:score()
