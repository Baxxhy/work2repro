import json,csv,re,hashlib
from pathlib import Path
W=Path('/root/Baxxhy/work2v2/specduel_lite/native_luna_1230/worker')
L=W.parents[1]/'native_sdk_lite100'
read=lambda p:json.loads(p.read_bytes())
d=read(W/'dispatch.json')
rows={}
for r in csv.DictReader((L/'cases.csv').open(encoding='utf-8-sig')):
 if r['A_broken']!='0' or r['A_missing']!='0':continue
 c=read((L/r['A_path']).parents[1]/'lock.json')['code']
 assert hashlib.sha256(c.encode()).hexdigest()==r['A_sha']
 b=('D' if int(r['A_detect']) else 'M')+('F' if int(r['A_gold']) or int(r['A_cross']) else 'P')
 rows[r['case']]=(r,c,b)
bench=Path('/root/Baxxhy/work2/benchmarks/SpecGuardBench')
lite={tuple(l.split('\t')[:2]) for l in (bench/'data/lite_set.tsv').read_text().splitlines() if l and not l.startswith('#')}
assert len(lite)==100
out={}
for k in 'G036 M042 M079 G026 M009 G024 G086 G072 M076 G001 M034 M039'.split():
 r,c,b=rows[k];s=r['slot'];v=d[s]
 assert (v['iid'],v['sid'])==(r['instance'],r['spec_id']) in lite and v['name'][0]==k[0]
 out[s]=dict(case=k,category=b,project=r['instance'].split('.')[0],spec=r['spec_id'],path=str(L/r['A_path'].split('/sdk/')[0]/'sdk/lock.json'),sha=r['A_sha'],net=float(r['A_net']),**{a:bool(int(r['A_'+a])) for a in ('faith','detect','cross','gold','missing','broken')})
 p=Path('slots')/s;p.mkdir(parents=True,exist_ok=True);(p/'A.py').write_text(c)
 print(k,s,v['requirement'][:95])
assert len({(d[s]['iid'],d[s]['sid']) for s in out})==12
Path('offline.json').write_text(json.dumps(out,indent=2))
Path('slots.txt').write_text('\n'.join(out))
