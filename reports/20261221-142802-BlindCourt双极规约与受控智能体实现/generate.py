from env import *
from dataclasses import asdict
def context(k):
    if not sg(k):return {}
    f=path(k)/'context.json'
    if not f.exists():save(f,remote(k,'context'))
    return read(f)
def emit(b,s,p=None,review=None):
    ctx=context(b.k)
    fmt=('Generate an SG Python certificate with module level target (actual imported callable), build_cases() yielding dicts with args tuple and kwargs dict ONLY, check_case(case) asserting final behavior via target(*case["args"], **case["kwargs"]). Check enclosing classes carefully. Bind target to a real bound METHOD if needed, do not import a class method from the module directly. Use literal args/kwargs in build_cases where possible. Code runs on the unmasked version. Keep imports, no test_ functions.' if sg(b.k) else 'Write a standalone pytest module, direct imports, independent test_* with 4-10 meaningful cases. Include direct calls using concrete literal arguments whenever feasible, exactly as bound in the rules if present. Do not guess undefined behavior.')
    body=dict(requirement=s.requirement,entries=s.entry_points,masked_context=ctx)
    if p is not None:
        rules=asdict(p)
        body['rules']={k:rules[k] for k in ('must_hold','free_dof','undefined_domains')}
    if review:body.update(review)
    for i in range(3):
        access='Return ONLY executable Python source now. No tools or read requests.' if not sg(b.k) or i==2 else 'You may instead return JSON {"read":"relative source path or exact search string"} for masked sources or {"probe":"SG certificate code"} to execute inside masked container.'
        a=b._invoke(fmt+' Target actual spec, no skips, no self-comparison, do not infer correct outputs from buggy version. Return Python only. '+access+json.dumps(body))
        if sg(b.k) and a.strip().startswith('{') and i<2:
            req=json.loads(a)
            if 'probe' in req:body['probe_result']=remote(b.k,'probe',code=req['probe'],sg=True)
            elif 'read' in req:body['masked_context'][req['read']]=remote(b.k,'explore',query=req['read'])
            continue
        if a.strip().startswith('{'):
            body['instruction']='Reading is unavailable. Write Python module now.'
            continue
        ast.parse(a)
        return a
    raise ValueError('no draft')
def start(k):
    try:
        b=Trial(k)
        x=spec(k)
        p=b.build_blind_epistemic_partition(x)
        code=emit(b,x,p)
        save(path(k)/'pre.json',dict(code=code,events=b.events))
        stamp(k,'draft',len(code))
    except Exception as e:stamp(k,'error',str(e)[-320:])
if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool:list(pool.map(start,plan['smoke']))
