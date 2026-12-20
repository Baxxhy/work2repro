from design import *
def repair(k):
 p=read('原位候选-12-20.json')[k]
 errors=dict(map(json.loads,open('原位诊断-12-20.jsonl')))[k]
 err=sorted(set(x for d in errors.values() for items in d['items'][k].values() for x in items.values() if x.startswith('error:')))
 payload=dict(context(k),signatures=read('辅助签名-12-20.json')[k.rsplit('_',1)[0]],prior=read(Path('.work')/k/'patch.json')['answer'],masked_errors=err)
 stage=GEN+"""\nRepair only the candidate function body using masked runtime diagnostics. Some helpers are missing in the masked repository; null in metadata means absent. NEVER change any global, other class, or other API, attach invented methods to a class or instance, or work around a missing external helper by reimplementing it. A failing test may itself be calling a nonexistent method, do not add it. Respect property objects and bare/decorated callable forms. Be precise about keyword signatures, local closures and wrappers, preserve the provided real descriptor types. p2 must NOT share any violating effect of n1 or n2. Return only def candidate(): as required."""
 def check(s):
  q=parse(s)
  if any(isinstance(n,ast.Name) and n.id=='candidate' for n in ast.walk(ast.parse(q['bodies']['p1']))):raise ValueError('no reference to candidate')
  return q
 q=ask(Path('.work')/k,'patchfix',stage,payload,check)
 print(k,len(q['bodies']['p1'].splitlines()),flush=True)
 return k,dict(meta=context(k),**q)
if __name__=='__main__':dump('修复候选-12-20.json',parallel(repair))
