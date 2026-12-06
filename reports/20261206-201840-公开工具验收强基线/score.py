import csv
import json
import subprocess
import sys
from pathlib import Path

root=Path(__file__).resolve().parent
normal,mutant=(Path(path).resolve() for path in sys.argv[1:])
def inputs(case):
    return {name:case[name] for name in ('ignore','glob')}
def key(case):
    return tuple(inputs(case).values())
def observe(binary,cases):
    # Reuse the tool fixture verbatim; this changes only its binary argument.
    result=subprocess.run(
        [sys.executable,str(root/'probe.py'),json.dumps([inputs(c) for c in cases]),str(binary)],
        capture_output=True,text=True,check=True,timeout=45,
    )
    return json.loads(result.stdout)
def outcome(case):
    return case['exit'], sorted(case['files'])
def difference(a,b):
    return {key(x) for x,y in zip(a,b) if outcome(x)!=outcome(y)}
with (root/'普通执行反馈配对结果-12-06.csv').open('w') as f, (root/'逐例执行-12-06.csv').open('w') as details:
    w=csv.writer(f,lineterminator='\n')
    item=csv.writer(details,lineterminator='\n')
    w.writerow(['suite','condition','commands','unique_queries','differing_queries','differing_queries_retained','distinct_final_inputs','normal_passes','mutant_passes','valid_and_kills'])
    item.writerow(['suite','condition','phase','ignore','glob','expected','normal','mutant'])
    batches=[(root,i,'tool' if i>4 else 'text') for i in range(1,9)]
    for folder,label in [('retry','tool_recheck'),('workspace','tool_workspace')]:
        if all((root/folder/f'pred-{i:02}.json').is_file() for i in range(1,5)):
            batches.extend((root/folder,i,label) for i in range(1,5))
    for folder,i,label in batches:
        trace=json.loads((folder/f'probes-{i:02}.json').read_text())
        cases=json.loads((folder/f'pred-{i:02}.json').read_text())['cases']
        assert len(cases)==4
        assert all(type(x['exit']) is int and type(x['files']) is list for x in cases)
        actual,changed=[observe(binary,cases) for binary in (normal,mutant)]
        correct=sum(outcome(x)==outcome(y) for x,y in zip(cases,actual))
        mutant_pass=sum(outcome(x)==outcome(y) for x,y in zip(cases,changed))
        for c,a,b in zip(cases,actual,changed):
            item.writerow([i,label,'final',*key(c),outcome(c),outcome(a),outcome(b)])
        queries=list({key(q):q for q in trace['queries']}.values())
        query_hits=set()
        for offset in range(0,len(queries),8):
            block=queries[offset:offset+8]
            a,b=[observe(binary,block) for binary in (normal,mutant)]
            assert [outcome(x) for x in a]==[outcome(x) for x in block]
            query_hits.update(difference(a,b))
            for x,y in zip(a,b):
                item.writerow([i,label,'query',*key(x),'',outcome(x),outcome(y)])
        final_inputs={key(c) for c in cases}
        w.writerow([i,label,trace['commands'],len(queries),len(query_hits),len(query_hits&final_inputs),len(final_inputs),correct,mutant_pass,correct==4 and mutant_pass<4])
