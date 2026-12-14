from pair import *
import re,ast
tests={(r['job'],r['key']):r for r in map(json.loads,open('record.jsonl'))}
def target(txt):
 for n in ast.parse(txt).body:
  if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='target':return ast.unparse(n.value)
  if isinstance(n,ast.ImportFrom):
   for e in n.names:
    if e.asname=='target':return n.module+'.'+e.name
 return '?'
def kind(o):
 return 'S' if o['sound'] else 'B' if o['gk']=='infra_error' else 'F' if o['gold'] else 'C' if o['det'] else '-'
def patch(k):
 return ' '.join(l.strip() for l in spec[k]['mutant_patch'].splitlines() if l[:1] in ('+','-') and l[1:3] not in ['++','--'])
