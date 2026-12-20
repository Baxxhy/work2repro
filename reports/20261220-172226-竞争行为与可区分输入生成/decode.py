"""Normalize adjacent JSON records from concurrent print calls; require exact input coverage."""
from pathlib import Path
import json,collections,sys
def parse(s):
 records=[];decoder=json.JSONDecoder()
 while s.strip():
  s=s.lstrip()
  r,end=decoder.raw_decode(s)
  assert len(r)==3 and r[1] in ['base','head'] and set(r[2])=={r[0]}
  records.append(r)
  s=s[end:]
 return records
if __name__=='__main__':
 src=Path('TE原始输出-12-20.txt');out=Path('TE执行-12-20.jsonl')
 if '--inspect' in sys.argv:
  s=(src if src.exists() else out).read_text()
  a=parse(s);c=collections.Counter(g for g,v,x in a)
  print('states',len(a),'pairs',sum(t==2 for t in c.values()),'waiting',[k for k,n in c.items() if n<2])
 else:
  s=src.read_text();rows=parse(s)
  expected={(k,v) for k in json.load(open('模型生成-12-20.json')) if k.endswith('-000') for v in ['head','base']}
  assert len(rows)==36 and {(k,v) for k,v,_ in rows}==expected
  fmt=''.join(json.dumps(x)+'\n' for x in rows)
  if '--write' in sys.argv:out.write_text(fmt)
  else:assert out.read_text()==fmt
  print('raw records decoded exactly',len(rows),'blank lines',len([l for l in s.splitlines() if not l.strip()]))
