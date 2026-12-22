from pathlib import Path
import json,sys,os,hashlib,concurrent.futures as cf
sys.path.insert(0,'deepagents_base')
import grade as g
arms=['Seed_B1','Review','D1','D2','Full']
keys=Path('sample.txt').read_text().split()
def collect(k):
    tests={}
    for a in arms:
        d=Path('.runs',a,k)
        for v in ('draft','final'):
            f=d/(v+'.py')
            tests[a+'_'+v]=f.read_text()
            if v=='final':assert hashlib.sha256(f.read_bytes()).hexdigest()==g.read(d/'done.json')['sha']
            elif a!='Seed_B1':assert tests[a+'_draft']==tests['Seed_B1_final']
    return tests
def grade(k):
    tests=collect(k)
    if all(Path('.scores',a,k+'.json').exists() for a in arms):return
    for i in range(3):
        try:
            results=(g.score_sg if '__' in k else g.score_te)(k,tests)
            for a in arms:
                m={v:results[a+'_'+v] for v in ('draft','final')}
                digest={v:hashlib.sha256(tests[a+'_'+v].encode()).hexdigest() for v in m}
                g.save(Path('.scores',a,k+'.json'),dict(sha=digest,results=m))
            print(k,'scored',flush=True)
            return
        except Exception as e:
            print(k,i,'error',str(e)[:300],flush=True)
            if i==2:raise
if __name__=='__main__':
    g.guard()
    g.groups={}
    for line in Path(os.environ['G'],'data/full_set.jsonl').read_text().splitlines():
        r=json.loads(line);g.groups.setdefault(r['instance_id'],[]).append(r)
    index={k:{a:hashlib.sha256(s.encode()).hexdigest() for a,s in collect(k).items()} for k in keys}
    dest=Path('suite_hashes.json')
    if dest.exists():assert g.read(dest)==index
    else:g.save(dest,index)
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(grade,keys))
