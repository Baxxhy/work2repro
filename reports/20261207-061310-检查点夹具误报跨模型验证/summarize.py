"""Verify the three matched code-by-manifest tests and produce publication tables."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
MODELS=('claude-opus-4-8','deepseek-v4-pro','gpt-5.5')
FIELDS=('python_version','seed','deterministic','accuracy')
FILE_NAMES=('报告与夹具逐次复跑-12-07.json','DeepSeek逐次复跑-12-07.json','GPT逐次复跑-12-07.json')


def sem(row):
    report=row['report']
    assert report['checkpoint']['valid'] and report['lineage']['valid'] and report['lineage']['depth']==2
    assert (row['exit']==0)==report['manifest']['valid']==report['overall_reproducible']
    return row['exit']==0


def summarize(data):
    rows=[]
    total,pairs,controls=0,0,0
    for model,record in zip(MODELS,data,strict=True):
        m={(r['stage'],tuple(r['changed']),r['repeat']):r for r in record['rows']}
        assert len(m)==96
        for stage,fields,i in m:
            if stage=='round3':
                assert sem(m[stage,fields,i])==sem(m['round4',fields,i])
                pairs+=1
        for stage in ('round3','round4'):
            for name,fields in [('original',()),('later_all',FIELDS),*[(n,(n,)) for n in FIELDS]]:
                actual=sum(sem(m[stage,fields,i]) for i in range(1,4))
                rows.append(dict(model=model,stage=stage,case=name,passes=actual,n=3))
                if name=='original' or (model=='deepseek-v4-pro' and name=='python_version'):
                    assert actual==3
                else:
                    assert actual==0
        additions=Counter()
        for x in record['additions']:
            y=x['report']
            assert y['histogram_enabled']
            if x['test']=='mismatch':
                assert x['exit']==1 and y['match'] is False
                mismatched=[z for z in y['tensor_results'] if z.get('shape_mismatch')]
                assert len(mismatched)==1 and 'diff_histogram' not in mismatched[0]
            else:
                assert x['exit']==0 and y['match'] is True
                hist={z['name']:z['diff_histogram']['exact'] for z in y['tensor_results']}
                assert hist=={'layer1.weight':12,'layer2.bias':6}
            additions[x['test']]+=1
        assert additions=={'same':3,'mismatch':3}
        total+=len(m)
        controls+=len(record['additions'])
    return rows,dict(report_executions=total,matched_code_pairs=pairs,additional_controls=controls)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('claude_report',type=Path)
    a=p.parse_args()
    contents=[json.loads((dir/name).read_text()) for dir,name in zip((a.claude_report,ROOT,ROOT),FILE_NAMES,strict=True)]
    rows,summary=summarize(contents)
    with (ROOT/'三模型固定夹具对照-12-07.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)
    (ROOT/'三模型复跑汇总-12-07.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
