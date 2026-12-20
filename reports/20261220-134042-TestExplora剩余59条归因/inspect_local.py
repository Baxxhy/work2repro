import json,csv,re,ast,difflib
from pathlib import Path as P
from collections import Counter
def load(p):return json.loads(P(p).read_text())
d=load('fix4/live/detail.json');o=load('fix4/live/outcomes.json')['tasks'];r=load('fix4/live/all-retries.json')
keys=sorted(set(r['excluded'])|{k for k,v in r['tasks'].items() if v['state']=='unpaired' and not v.get('later_retry')}-r['external_fixture_diagnostics'].keys())
for k in keys:
 a=d[k]
 if k in r['excluded']: continue
 rr=r['tasks'][k]
 pr=(P('out')/k/'prompt.txt').read_text()
 gen=(P('out')/k/'test_generated.py').read_text()
 v=o[k]
 ed=''
 if v.get('variants'):
  p=P(v['variants'][0]['path']).parent
  for f in p.rglob('test_generated.py'):
   if (f.parent/'score.json').exists():
    ed=f.read_text();break
 text=';'.join(l[:88] for l in difflib.unified_diff(gen.splitlines(),ed.splitlines()) if l.startswith('+') and not l.startswith('+++'))[:100]
 def find(issue):
  x=re.search(r"(?:name |named |attribute |argument )'([^']+)'",issue)
  if not x:return '-'
  name=x[1]
  ls=[l.strip() for l in pr.splitlines() if re.search(r'\b'+re.escape(name)+r'\b',l)]
  return name+'='+str(len(ls))+' '+next((l[:82] for l in ls if name in l),'')
 print(k,find(a['reason']),'|',find(rr['reason']),'|',text)
