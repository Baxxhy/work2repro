import json,ast,traceback,time
def compact(rows):
 rows=sorted(rows,key=lambda r:r['status']=='pass')
 return json.dumps(rows,ensure_ascii=False)[:4500]
def outcome(x):
 rows=x.get('rows',[])
 if not rows or any(r['status']=='error' or not r['calls'] for r in rows):return 'error'
 if any(e.get('exception','').startswith(('AssertionError','ImportError','NameError','ModuleNotFoundError','SyntaxError')) for r in rows for e in r['calls']):return 'error'
 return 'reject' if any(r['status']=='reject' for r in rows) else 'pass'
def go(D,run,base,A,req,Session,schema,save):
 common=dict(requirement=req,visible_source=base['source'][:12000],draft=A,execution=compact(base['rows']))
 save(D/'input.json',common)
 rules='Use only these data. The requirement is authoritative. Source and draft can be wrong. Keep existing target, no repository edits, no tools, no scoring speculation. Limit reasoning to about 1800 tokens per step.'
 def ask(stage,instruction,payload,keys):
  log={}
  save(D/(stage+'.request.json'),dict(instruction=rules+instruction,data=payload))
  with Session(rules+instruction) as sess:
   reply=sess.ask(json.dumps(payload,ensure_ascii=False),schema(*keys),log)
  save(D/(stage+'.json'),dict(reply=reply,cost=log))
  print(stage,log,flush=True)
  return reply
 def ordinary():
  review=ask('B1',' Critique current inputs and assertions using ordinary execution feedback. Up to three short findings each, 750 words total. Do not construct substitute implementations.',common,['inputs','assertions'])
  return ask('B2',' Self-Refine: review this critique against ordinary execution feedback and requirement. Prioritize sound concrete input and assertion edits. No substitute implementations. 500 words max.',dict(common,review=review),['plan'])
 def contrast():
  keys=[k+str(i) for k in ('violation','legal') for i in range(1,4)]
  proposals=ask('C1',' Propose up to three distinct requirement violations that pass ALL draft cases and up to three legal variants the draft rejects. Each field is empty or raw Python defining only def substitute(*args, **kwargs): with a short docstring explaining why. It replaces target on every call. Only real (original callable) and builtins available, local pure imports allowed. Use actual args, optionally call real. No access to tests, globals, filesystem, process or network. No asserts or injected assertion errors. Prefer small observable changes. 750 words total.',common,keys)
  trials={}; eligible={}
  for k,code in proposals.items():
   if not code.strip():continue
   t=trials[k]=dict(code=code,valid=False,fixed=False)
   try:
    tree=ast.parse(code)
    assert len(tree.body)==1 and isinstance(tree.body[0],ast.FunctionDef) and tree.body[0].name=='substitute'
    assert not any(isinstance(n,(ast.Assert,ast.Global,ast.Nonlocal)) or isinstance(n,ast.Name) and n.id in ('globals','exec','eval','open','AssertionError','__import__','locals') for n in ast.walk(tree))
    x=run(A,code);x.pop('source',None);t.update(before=x,outcome=outcome(x))
    if t['outcome']==('pass' if k.startswith('v') else 'reject'):
     eligible[k]=dict(code=code,trace=compact(x['rows'])[:1800],outcome=t['outcome'])
   except Exception:t['error']=traceback.format_exc()[-400:]
  save(D/'trials.json',trials)
  checks=ask('C2',' Verify candidates against requirement and execution. YES only for definite observable noncompliance accepted by all tests (violation), or compliant behavior rejected by an unjustified assertion (legal). Check actual inputs, domain, exceptions and state. Reject technical failures, unchanged behavior, duplicates, uncertain or incomplete evidence. For each key output YES|exact contiguous requirement quote|reason with observed evidence or NO|reason. Absent keys NO. Max 500 words.',dict(common,candidates=eligible),keys)
  evidence={}
  for k,v in eligible.items():
   parts=checks[k].split('|',2)
   if len(parts)==3 and parts[0].strip()=='YES' and parts[1].strip() and parts[1].strip() in req and parts[2].strip():
    trials[k]['valid']=True
    evidence[k]=dict(v,verification=checks[k])
  save(D/'trials.json',trials)
  return evidence
 for arm in 'BC':
  try:
   info=ordinary() if arm=='B' else contrast()
   action='Apply the reviewed ordinary feedback.' if arm=='B' else 'Use only verified counterexamples for targeted input or oracle edits. If none keep draft unchanged.'
   reply=ask(arm+'3',' '+action+' One revision only. Return code as entire raw Python module or empty to retain draft. Preserve imports needed, same direct target assignment, build_cases() yielding fresh dicts with args (tuple/list) and kwargs (dict), no assertions in factory. check_case(case) calls target(*case["args"], **case["kwargs"]) and raises AssertionError on requirement violation. Must handle other valid cases too. No substitute in final code. Explain briefly in Chinese.',dict(common,feedback=info),['reason','code'])
   code=reply['code'] if reply['code'].strip() and (arm=='B' or info) else A
   (D/(arm+'.py')).write_text(code)
   x=run(code)
   save(D/(arm+'-visible.json'),x)
   if arm=='C':
    trials=json.loads((D/'trials.json').read_text())
    for k,v in info.items():
     y=run(code,v['code']);y.pop('source',None)
     trials[k].update(after=y,fixed=bool(x.get('entry')==base['entry'] and outcome(y)==('reject' if k.startswith('v') else 'pass')))
    save(D/'trials.json',trials)
  except Exception:
   (D/(arm+'.error')).write_text(traceback.format_exc())
   traceback.print_exc()
