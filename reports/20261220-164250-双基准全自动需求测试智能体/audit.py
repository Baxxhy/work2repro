"""Second ordinary self-review, and a blind contract call, on the same executable scenario code."""
from agent import *
CONTRACT="""You are an independent contract analyst. Derive the admissible and forbidden behavior for each concrete probe FROM THE REQUIREMENT, considering the supplied input and public API. The acceptance assertions have been removed. Observations b0,b1,... are facts about the actual outcome, NOT requirements just because they are computed. Identify the exact obligation. Do not require incidental details, one arbitrary representation, undocumented order/exception text, or effects of independent functionality. Do not consult other tests. Never derive expected behavior from the implementation under test.
For each function return a domain D (only universally true logical dependencies among observed booleans, True if none), G (sufficient for definitely allowed), B (sufficient for definitely violating). These formulas classify outcomes, not inputs. Do not constrain D to desired results. Use raw observation identifiers in Python Boolean formulas with only and, or, not, parentheses, True/False. G and B should be disjoint within D. Leave unclear cases outside both. When impossible to decide from the requirement or the probe lacks necessary observations, give G=False,B=False. Include a short EXACT supporting verbatim substring of the requirement in evidence, and a short reason. Output JSON object keyed by the EXACT test function names, each value an object with string fields D, G, B, evidence, reason. No markdown."""
SELF="""Do a final independent self-review of the current tests against the requirement. Change only the acceptance expression if needed. Retain the original when correct. Do not impose unrelated details, or weaken meaningful checks. Each function's final assertion must evaluate to True for correct behavior and False on plausible violations. Return JSON mapping every EXACT test function name directly to its Python Boolean assertion expression as a string. Use only that function's observation names b0 to b5, and/or/not, parentheses. No 'assert' in the string, constants, comparisons or markdown."""
def stage(folder,inp,src,obs,role):
 blind=role=='contract'
 m=ast.parse(src)
 if blind:
  for f in m.body:
   if isinstance(f,ast.FunctionDef):f.body.pop()
 def parse(ans):
  a=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',ans.strip()))
  if not isinstance(a,dict) or set(a)!=set(obs):raise ValueError('expected all exact function names')
  for k,y in a.items():
   if blind:
    if not isinstance(y,dict) or not all(isinstance(y.get(n),str) for n in ('G','D','B','evidence','reason')):raise ValueError('contract fields must be strings')
    for n in 'DGB':parse_expr(y[n],obs[k][0])
   else:
    if not isinstance(y,str):raise ValueError('expression string')
    body=parse_expr(y,obs[k][0])
    if not any(isinstance(v,ast.Name) for v in ast.walk(body)):raise ValueError('constant')
  return a
 return ask(folder,role,CONTRACT if blind else SELF,dict(inp,probes=ast.unparse(m)),parse)
def action(row,role,d):
 folder=d/row['key'];inp={k:row[k] for k in ('text','context')}
 try:
  src,obs=validate(json.load(open(folder/'review.json'))['answer'])
  stage(folder,inp,src,obs,role)
  print('OK',row['key'],role,flush=True)
 except Exception as e:print('FAIL',row['key'],role,type(e).__name__,str(e)[:85],flush=True)
if __name__=='__main__':
 rows=list(map(json.loads,open(sys.argv[1])));d=Path(sys.argv[2]);sent=set();deadline=time.time()+1500
 with cf.ThreadPoolExecutor(int(sys.argv[3])) as pool:
  while True:
   for row in rows:
    k=row['key']
    if k not in sent and (d/k/'review.json').exists():
     for role in ('contract','self'):pool.submit(action,row,role,d)
     sent.add(k)
   if len(sent)==len(rows) or time.time()>deadline or (d/'stop_waiting').exists():break
   time.sleep(4)
