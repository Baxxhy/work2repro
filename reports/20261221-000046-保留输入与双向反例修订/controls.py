"""Positive controls. Alter the predicate at actual AST assert lines, never add to the main runs."""
from align import *
import collections
def main():
 out=[]
 for ds in ['TE','SG']:
  if not P(ds+'-calls.json').exists():continue
  for k,x in load(ds+'-calls.json').items():
   r=db[k];q=parse(x['audit']['answer'])
   for m,d in zip(q['models'],x['alignment']['checks']):
    if d.get('over')!='unsat' or d.get('under')!='unsat':continue
    t=ast.parse(r['code']);a=next((n for n in ast.walk(t) if isinstance(n,ast.Assert) and n.lineno==m['line']),None)
    if not a:continue
    # Negation of an aligned satisfiable nontrivial check must expose both directions.
    body=ast.unparse(a.test)
    source='\n'*(m['line']-1)+'assert not ('+body+')'
    try:res=check(dict(r,code=source),m)
    except Exception as e:res={'error':str(e)}
    res.pop('witnesses',None)
    out.append(dict(task=k,line=m['line'],ds=ds,original=body,inverted=res))
 print('inverted tests',len(out),'both sat',sum(q['inverted'].get('over')==q['inverted'].get('under')=='sat' for q in out))
 for row in out:
  if 'error' in row['inverted']:print(row['task'],row['line'],row['inverted']['error'])
 dump('反转阳性对照-12-21.json',out)
if __name__=='__main__':main()
