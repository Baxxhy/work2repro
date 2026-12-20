"""Exploratory finite static check. Targets are hypothesized via cross-group names, never read benchmark labels."""
from generate import *
from collections import Counter
import hashlib
def calls(src):
 t=ast.parse(src);fn=next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=='observe')
 for node in ast.walk(fn):
  if isinstance(node,ast.Call):yield node.func,node.keywords
  if isinstance(node,(ast.FunctionDef,ast.ClassDef)):
   for dec in node.decorator_list:
    if isinstance(dec,(ast.Name,ast.Attribute)):yield dec,[]
def name(n):
 if isinstance(n,ast.Name):return n.id
 if isinstance(n,ast.Attribute):return n.attr
 return ''
def names(s):
 return {name(x) for x,kw in calls(s) if '_' in name(x).strip('_')}
def gate(r,seeds):
 text=r['text'];src=seeds[r['key']]['solo_cross']
 vocabulary=Counter(z for k,v in seeds.items() if k!=r['key'] for z in names(v['solo_cross']))
 matches=[]
 for z,count in vocabulary.items():
  if z.startswith('_'):continue
  pat=r'\b'+r'[_\s-]+'.join(map(re.escape,z.split('_')))+r'\b'
  m=re.search(pat,text,re.I)
  if m:matches.append((count,len(z),z,m.group()))
 if not matches:return None
 count,length,z,quote=max(matches)
 head=re.match(r'([a-zA-Z_]\w*)\s*:',text)
 key=head[1] if head and re.search(r'\bdefaults?\b',text,re.I) else ''
 sites=[kw for x,kw in calls(src) if name(x)==z]
 def state(kw):
  if not key:return 'present'
  if any(p.arg is None for p in kw):return 'opaque'
  a=next((p.value for p in kw if p.arg==key),None)
  if a is None:return 'omitted'
  return 'fixed' if isinstance(a,ast.Constant) and a.value is not None else 'supplied'
 modes=list(map(state,sites))
 flag='absent' if not sites else 'masked_candidate' if key and not set(modes)&{'opaque','omitted'} else 'unresolved' if 'opaque' in modes else 'candidate'
 return dict(phrase=quote,possible_symbol=z,other_drafts=count,default_option=key,sites=modes,diagnosis=flag)
if __name__=='__main__':
 rows=list(map(json.loads,open('.inputs')));seeds=json.load(open('SG_probes.json'))
 d={r['key']:gate(r,seeds) for r in rows}
 for k,v in d.items():
  if v:print(k,v)
 dump('触发检查-12-20.json',d)
