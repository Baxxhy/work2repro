import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
save=sys.argv[1]
sys.argv[1]='definitions'
# Load only the predicates; experiment entry points remain separate.
exec((root/'score.py').read_text().split("if sys.argv[1]=='prepare':")[0])
path=root/'implicit'
prompts=json.loads((root/'blind.json').read_text())
frozen=[]
for i,t in enumerate(tasks):
    prompt=prompts[2*i+1]
    short_change=t['change'].split('. ')[0]+'.'
    frozen.extend([prompt.replace(t['change'],short_change),prompt])
if save=='prepare':
    (path/'blind.json').write_text(json.dumps(frozen,indent=2))
else:
    with (root/'保留义务对照-12-06.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['task','arm','cases','normal','stale','overbroad','lost_exception'])
        for i,t in enumerate(tasks):
            for offset,arm in enumerate(['implicit','repeated']):
                cs=json.loads((path/f'pred-{2*i+offset+1:02}.json').read_text())['cases']
                assert 4<=len(cs)<=8
                assert all(type(c[t['number']]) is int and c[t['number']]>=0 and all(type(c[k]) is bool for k in (t['group'],t['fixed'],'expected')) for c in cs)
                w.writerow([t['name'],arm,len(cs),*run(t,cs)])
