from pathlib import Path
import sys,json,re,csv
phase=sys.argv[1]
keys=Path('sample.txt').read_text().split()
def read(p):return json.loads(p.read_text())
for i in map(int,sys.argv[2:]):
 k=keys[i];p=Path('.runs',phase,k);raw=read(Path('.scores',phase,k+'.json'))
 v=raw['results']['final'];g='gold' if i<20 else 'head';b=k.rsplit('_',1)[1] if i<20 else 'base'
 print(i,k,read(p/'done.json')['status'])
 events=list(map(json.loads,(p/'events.jsonl').open()))
 print(' '.join(e['name'] for e in events if e['kind']=='start'))
 lines=(p/'final.py').read_text().splitlines()
 if not lines:
  for f in p.glob('calls/*/result.json'):print(read(f)['text'][:135])
  continue
 print(' '.join(str(n)+':'+l.strip() for n,l in enumerate(lines,1) if re.search(r'assert |target\(|raises\(|def test|\.raises|return \[',l))[:490])
 for z in [g,b]:
  a=v[z]
  if z==g or i>=20:
   print(z,str(a.get('error',''))[:150],str(a.get('trace',''))[:70],str(a.get('tests','')).count('failed'))
   for msg in list(dict.fromkeys((a.get('errors',{}) or {}).values() if isinstance(a.get('errors'),dict) else a.get('errors',[])))[:2]:print(str(msg)[-194:])
 if i<20: print('spec',read(Path('.private/input.json'))[k]['text'][:277])
