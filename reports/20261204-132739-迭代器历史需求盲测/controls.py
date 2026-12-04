import subprocess,sys,os,json
from pathlib import Path
p=Path(__file__).resolve().parent
root=Path(sys.argv[1])
if len(sys.argv)>2:
    import more_itertools as m
    func=sys.argv[2]
    records=[]
    if func=='all_unique':
        class Key:
            def __init__(self,truth):self.truth=truth
            def __bool__(self):return self.truth
            def __call__(self,x):return x.lower()
        for key in (False,True):
            for items in (['A','a'],['A','B']):
                records.append([key,items,m.all_unique(items,Key(key))])
    if func=='split_before':
        for items in ([],[1,2]):
            for limit in (0,1):records.append([items,limit,list(m.split_before(items,lambda x:x==2,maxsplit=limit))])
    if func=='interleave_evenly':
        for groups in ([],[[1]]):
            for explicit in (False,True):
                try:result=list(m.interleave_evenly(groups,lengths=list(map(len,groups)))) if explicit else list(m.interleave_evenly(groups))
                except Exception as e:result=type(e).__name__
                records.append([groups,explicit,result])
    print(json.dumps(records));sys.exit()
out={}
for t in json.loads((p/'selection.json').read_text()):
    name=t['name'];out[name]={}
    for side in ('before','after'):
        env=dict(os.environ,PYTHONPATH=str(root/name/side))
        out[name][side]=json.loads(subprocess.check_output([sys.executable,__file__,str(root),name],env=env,text=True))
(p/'controls.json').write_text(json.dumps(out,indent=2))
for name,pair in out.items():print(name,[(a,b) for a,b in zip(pair['before'],pair['after']) if a!=b])
