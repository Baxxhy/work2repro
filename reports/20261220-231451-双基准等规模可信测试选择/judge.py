from agent import ask,dump,sha
import json,ast,sys,concurrent.futures as cf,re
from pathlib import Path as P
def read(f):return json.loads(P(f).read_text())
def atoms(code):
 t=ast.parse(code);out={}
 for n in ast.walk(t):
  kind=None
  if isinstance(n,ast.Assert):kind='assert'
  elif isinstance(n,ast.Raise):kind='raise'
  elif isinstance(n,ast.ExceptHandler):kind='catch'
  elif isinstance(n,ast.Call):
   c=ast.unparse(n.func)
   kind='raises' if 'raises' in c else 'mock' if any(q in c.lower() for q in ['mock','patch','setattr']) else 'call'
  if kind:
   s=ast.unparse(n.type) if kind=='catch' and n.type else ast.unparse(n)
   out.setdefault(n.lineno,[]).append([kind,s[:160]])
 return dict(sorted(out.items()))
def decode(s):return json.loads(re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$','',s.strip()))
SELF="""Select the most trustworthy, discriminating tests for this exact requirement. Review the ACTUAL code and each candidate independently. Avoid assumptions, invalid calls, brittle checks or vacuous tests. Prefer cases that expose plausible implementation faults while passing correct versions. Return a JSON list of exactly three different positive 1-based candidate numbers in priority order, best single case first. Consider complementary coverage. No other text."""
EVID="""Audit the supplied tests against ONLY the provided requirement. Return JSON {"clauses":["exact continuous quote",...],"cases":[[1,[1,2],[[line,tier],...]], ...]}. Use at most 8 distinct short (6 to 140 characters) VERBATIM requirement quotes as atomic obligations, never quote test code. For every candidate in order give its 1-based number, list of 1-based clause numbers DIRECTLY tested (empty if none), and evidence grades for material atomic checks as [source_line,tier] in the numbered code. Include at least one line per case. Decompose assertions/expected exceptions, mock interaction, setup, inputs and call assumptions on the executed path. Include material ungrounded assumptions. Grade 1 if directly entailed, 2 if plausible but conditional, overspecific or free to vary, 3 if unsupported, guessing internals, incorrect or vacuous. Do not treat a general API statement as entailing all exact boundary results. Grade parameters individually. Do not pick tests. Use only numeric arrays for cases, no prose. No missing candidates."""
def run(k,r,stage):
 folder=P('.jobs')/k
 n=len(r['ids']);ids=list(range(1,n+1))
 code=r['code'];L=len(code.splitlines())
 body=dict(requirement=r['text'],numbered_code='\n'.join(f'{j} {v}' for j,v in enumerate(code.splitlines(),1)),candidates=dict(zip(ids,r['ids'])))
 def validate(s):
  v=decode(s)
  if stage=='review':
   if type(v)!=list or len(v)!=3 or len(set(v))!=3 or not set(v)<=set(ids):raise ValueError('need 3 distinct ids')
  else:
   if not isinstance(v,dict) or not isinstance(v['clauses'],list) or len(v['clauses'])>8:raise ValueError('clauses')
   if [x[0] for x in v['cases']]!=ids:raise ValueError('require every id in order up to '+str(n))
   for i,c,a in v['cases']:
    if not a or any(not(1<=l<=L and t in (1,2,3)) for l,t in a):raise ValueError('line/tier invalid')
  return v
 if stage=='evidence':body['atom_types']={j:sorted(set(a[0] for a in arr)) for j,arr in atoms(code).items()}
 return ask(folder,stage,SELF if stage=='review' else EVID,body,validate)
def main():
 d=read(sys.argv[1])
 def one(it):
  k,s=it
  try:run(k,d[k],s);print(k,s,'ok',flush=True)
  except Exception as e:print('FAIL',k,s,str(e)[:130],flush=True)
 with cf.ThreadPoolExecutor(int(sys.argv[2])) as pool:list(pool.map(one,[(k,s) for k in d for s in ('review','evidence')]))
if __name__=='__main__':main()
