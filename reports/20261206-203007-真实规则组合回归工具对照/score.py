import csv,itertools,json,os,subprocess,sys
from pathlib import Path
from local_oracle import git_result
root=Path(__file__).resolve().parent
if sys.argv[1]=='worker':
    from pathspec import GitIgnoreSpec
    rows=json.load(sys.stdin)
    print(json.dumps([GitIgnoreSpec.from_lines(r['patterns'],backend='simple').match_file(r['path']) for r in rows]))
    raise SystemExit()
source=Path(sys.argv[1]).resolve()
rows=[]
def append(phase,n,paths,patterns,expected=None):
    git=git_result(paths,patterns)
    for j,r in enumerate(git):
        target=None if expected is None else expected[j]
        rows.append({'phase':phase,'suite':n,'case':j+1,'path':r['path'],'patterns':patterns,'git':r['ignored'],'expected':target})
for parts in itertools.product(('vendor','node_modules'),('bin','.bin'),('x.txt','.x.txt')):
    append('grid',0,['/'.join(parts)],['.*','!**/node_modules/**'])
append('earlier',0,['build/keep.log'],['build','!keep.log'],[True])
append('earlier',0,['build/keep.log'],['build/*','!keep.log'],[False])
for i in range(1,7):
    final=json.loads((root/f'pred-{i:02}.json').read_text())['cases']
    assert len(final)==4 and all(type(r['ignored']) is bool for r in final)
    append('final',i,[r['path'] for r in final],['.*','!**/node_modules/**'],[r['ignored'] for r in final])
    trace=json.loads((root/f'probes-{i:02}.json').read_text())
    paths=list(dict.fromkeys(r['path'] for r in trace['queries']))
    for k in range(0,len(paths),12):
        append('query',i,paths[k:k+12],['.*','!**/node_modules/**'])
    expected={r['path']:r['ignored'] for r in trace['queries']}
    assert all(r['git']==expected[r['path']] for r in rows if r['phase']=='query' and r['suite']==i)
for key,folder in [('before132','f404ca4/before'),('after132','f404ca4/after'),('before144','1f65b8d/before'),('after144','1f65b8d/after')]:
    values=json.loads(subprocess.check_output([sys.executable,__file__,'worker'],input=json.dumps(rows),env={**os.environ,'PYTHONPATH':str(source/folder)},cwd='/tmp',text=True,timeout=20))
    for r,val in zip(rows,values,strict=True):
        r[key]=val
assert all(r['git']==r['after144'] for r in rows)
with (root/'全量回放-12-06.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
with (root/'套件配对-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','arm','verified_queries','distinguishing_queries','distinct_final_paths','assertions_correct','valid_detects'])
    for i in range(1,7):
        final=[r for r in rows if r['phase']=='final' and r['suite']==i]
        query=[r for r in rows if r['phase']=='query' and r['suite']==i]
        correct=sum(r['expected']==r['after144'] for r in final)
        unique=len({r['path'] for r in final})
        w.writerow([i,'tool' if i>3 else 'text',len(query),sum(r['before144']!=r['after144'] for r in query),unique,correct,unique==correct==4 and any(r['expected']!=r['before144'] for r in final)])
