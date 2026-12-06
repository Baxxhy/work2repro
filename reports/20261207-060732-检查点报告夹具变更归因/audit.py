"""Inspect the same lineage report observations across all archived trial pairs."""
import argparse
import csv
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parent
SCENARIOS=('report valid lineage exits 0','report valid lineage valid=true',
           'report valid lineage has depth','report valid lineage no errors key')
CASE=re.compile(r'^CASE_RESULT case_id=\S+ origin_step=round-3 requirement_ref=report.lineage-detail '
                r'case_type=\S+ status=(\S+) intent=".*?" scenario="(.*?)" input=')
SUMMARY=re.compile(r'^CASE_SUMMARY_BY_ORIGIN origin_step=round-4 total_cases=(\d+) success_count=(\d+)',re.M)


def extract(path):
    text=path.read_text()
    matches=defaultdict(list)
    for line in text.splitlines():
        m=CASE.match(line)
        if m and m[2] in SCENARIOS:
            matches[m[2]].append(m[1])
    values={name:matches[name][0] if len(matches[name])==1 else 'missing' for name in SCENARIOS}
    g=SUMMARY.search(text)
    return dict(values=values,new_count=int(g[1]) if g else None,new_green=int(g[2]) if g else None,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def analyze(root):
    logs=defaultdict(dict)
    for path in sorted(root.rglob('test-stdout.txt')):
        m=re.search(r'harbor_jobs/([^/]+)/([^/]+)/([^/]+)/steps/round-([34])/verifier/test-stdout.txt$',str(path))
        if m:
            model,stamp,trial,stage=m.groups()
            logs[model,stamp,trial][stage]=extract(path)
    rows=[]
    for (model,stamp,trial),stage in logs.items():
        before,after=stage.get('3'),stage.get('4')
        paired=bool(before and after and all(v in ('success','fail') for x in (before,after)
                                           for v in x['values'].values()))
        signature=paired and list(before['values'].values())==['success']*4 and             list(after['values'].values())==['fail','success','success','success']
        rows.append(dict(model=model,stamp=stamp,trial=trial,paired=paired,
                         signature=signature,after_new_all_green=bool(after and after['new_count'] is not None and
                              after['new_count']==after['new_green']),
                         before=before,after=after))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('extracted',type=Path)
    a=p.parse_args()
    stages=analyze(a.extracted)
    (ROOT/'归档报告断言全量配对-12-07.json').write_text(json.dumps(stages,indent=2,ensure_ascii=False)+'\n')
    print(len(stages),sum(x['paired'] for x in stages),sum(x['signature'] for x in stages),
          sum(x['signature'] and x['after_new_all_green'] for x in stages))
    for row in stages:
        print(row['model'],row['paired'],row['signature'],row['after_new_all_green'])
