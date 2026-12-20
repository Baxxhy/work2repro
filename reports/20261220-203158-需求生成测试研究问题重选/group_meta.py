"""Prepare anonymized function membership and verify both versions from the existing execution record."""
import json,hashlib,ast,sys,csv
from pathlib import Path
from collections import Counter
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../../benchmarks/testexplora-local')
d=list(csv.DictReader(open('../20261220-154728-双基准失败对照/TE用例-12-20.csv')))
ref={(x['id'],int(x['index'])):x['direction'] for x in d}
out=[];stats=Counter()
for r in json.load(open(base/'lite517/merged.json')):
 if not r.get('score'):continue
 k=r['task'];head=r['score']['head'];old=r['score']['base']
 assert list(head)==list(old)
 p=next(p for p in [Path(r.get('logs',''))/'test_generated.py',Path('out')/k/'test_generated.py',Path(r.get('path','')).parent/'test_generated.py'] if (base/p).is_file() and hashlib.sha256((base/p).read_bytes()).hexdigest()==r['test_sha'])
 t=ast.parse((base/p).read_text())
 defs={n.name:n.lineno for n in ast.walk(t) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test')}
 groups={};lines=[]
 for j,x in enumerate(head,1):
  assert old[x][0]+head[x][0]==ref[k,j]
  key=x.split('[',1)[0]
  line=defs.get(key.split('::')[-1],0)
  lines.append(line)
  out.append(dict(task=k,index=j,group=groups.setdefault(key,len(groups)+1),line=line))
 stats['ordered' if all(lines) and lines==sorted(lines) else 'unresolved']+=1
print(stats)
assert len(out)==len(ref)
with open('函数分组-12-20.csv','w') as f:
 w=csv.DictWriter(f,list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
