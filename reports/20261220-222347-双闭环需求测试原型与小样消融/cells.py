"""Blind behavior synthesis: the model never sees the test predicate, benchmark scores or code under test."""
from draft import *
import time
PROMPT="""Design a finite behavior model independent of the hidden test predicate. You see only the requested behavior and code for six public observations. Return a JSON array of exactly six objects in order. Each has:
{"i":0,"condition":"concise abstract input features","a":value,"b":value,"bad":value,"kind":"same|free|dispute|unknown","why":"what clause is being checked and why alternatives differ","mutation":"semantic error description"}
Values are actual hypothetical outputs of observe(i) in its exact JSON representation, not labels, code strings, or direct API results before observe's projection. a is the best supported correct outcome. b is the strongest plausible other interpretation at that input or another legit representation. Use same and b=a when unique; free if both allowed under the SAME rule; dispute if they would induce conflicting decisions under distinct interpretations (include seriously plausible defaults/protocol ambiguities even if a doc may resolve them); unknown if none justifiable. bad must be a single concrete observed value violating ALL interpretations: change only the key requirement via boundary, missing edge, altered default or broken relation. For booleans with conflicting a,b there is NO valid bad, use bad=a (discarded). Prefer realistic near misses over invalid types; no extra keys in values. Avoid fabricating outputs for unmodelable cases, use unknown. Never inspect repository. Keep each explanation under 30 words."""
def decode(s):
 return json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',s.strip()))
def parse_cells(s):
 a=decode(s)
 if type(a)!=list or len(a)!=6:raise ValueError('need six rows')
 for i,r in enumerate(a):
  if r['i']!=i or r['kind'] not in ['same','free','dispute','unknown']:raise ValueError('bad row or kind')
  for k in ('a','b','bad','condition','why','mutation'):
   if len(json.dumps(r[k],allow_nan=False))>1200:raise ValueError('simplify values')
  if r['a']==r['b'] and r['kind']!='unknown':r['kind']='same'
  if r['kind']=='same':r['b']=r['a']
 return a
def without(s,drop):
 t=ast.parse(s);t.body=[n for n in t.body if not isinstance(n,ast.FunctionDef) or n.name!=drop]
 return ast.unparse(t)
def cell(k,r):
 folder=Path('.work')/k
 for _ in range(160):
  if (folder/'draft.json').is_file():break
  time.sleep(2)
 src=parse(json.load(open(folder/'draft.json'))['answer'])
 return ask(folder,'cells',PROMPT,dict(r,observation=without(src,'accept')),parse_cells)
if __name__=='__main__':launch(cell)
