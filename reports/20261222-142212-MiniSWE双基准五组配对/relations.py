"""Optional requirement tools. All proposed Python and test code run inside Repo."""
from base import *
def put(env,path,body):
    blob=base64.b64encode(body.encode()).decode()
    for i in range(0,len(blob)+1,60000):
        cmd='printf %s '+shlex.quote(blob[i:i+60000])+' | base64 -d '+('>>' if i else '>')+shlex.quote('/tmp/'+path)
        if env.raw(cmd)['returncode']:raise RuntimeError('write failed')
def answer(model,question):
    s=model.request(question)['text'].strip()
    if s.startswith('```'):s=s.split('\n',1)[1].rsplit('```',1)[0]
    return s.strip()
def plan(k,env,model):
    src=answer(model,'''Work from the public requirement only. Return Python code ONLY defining a no-argument function relations() yielding a compact set of tuples (kind, basis, left, right, observe). kind="change": changing one controlled input forces a different outcome. "keep": must preserve a particular fact. "exact": compute a known answer for a simple instance by definition or enumeration; right in this case is the expected value. For change and keep left and right are DIFFERENT small dictionaries of actual argument names to concrete values, for exact only left is such a dict. Use real signature names. Prefer direct constructible calls. basis is a short excerpt of the requirement. observe names a specific observable property. Use Python computation, no implementation calls. If requirements insufficient return [].\n'''+json.dumps(data[k]))
    script=src+"\nimport json\nprint('REL='+json.dumps(list(relations())))"
    put(env,'relations.py',script)
    res=env.raw('python /tmp/relations.py')
    try:rows=json.loads(res['output'].split('REL=')[-1])
    except ValueError:rows=[]
    selected=[]
    for r in rows if isinstance(rows,list) else []:
        if not isinstance(r,list) or len(r)!=5:continue
        kind,basis,a,b,obs=r
        if kind not in ('change','keep','exact') or not isinstance(a,dict) or not a:continue
        if kind!='exact' and (not isinstance(b,dict) or not b or a==b):continue
        selected.append(dict(id=len(selected),kind=kind,basis=basis,left=a,right=b,observe=obs,quoted=bool(str(basis).strip()) and ' '.join(str(basis).split()) in ' '.join(data[k]['text'].split())))
    save(env.folder/'plan.json',dict(source=src,run=res,relations=selected))
    return selected

def materialize(env,src):
    put(env,'test_delivery.py',src)
def observe(k,env,src,trial=None):
    materialize(env,src)
    put(env,'observe.py',Path('observe.py').read_text())
    put(env,'options.json',json.dumps(dict(entries=data[k]['entries'],sg='__' in k,trial=trial)))
    result=env.raw('python /tmp/observe.py')
    try:
        d=json.loads(result['output'].rsplit('RESULT=',1)[-1])
        if not isinstance(d.get('calls'),list):raise ValueError()
        return d
    except Exception:return dict(calls=[],outcomes={},errors={'probe':result['output'][-260:]},assertions=[])
def matches(a,b):
    if isinstance(a,dict):
        return isinstance(b,dict) and all(k in b and matches(v,b[k]) for k,v in a.items())
    return type(a)==type(b) and a==b

def join(plans,trace):
    rows=[]
    for r in plans:
        left=[e for e in trace['calls'] if matches(r['left'],e['args'])]
        if r['kind']=='exact':pairs=[(x,None) for x in left]
        else:
            right=[e for e in trace['calls'] if matches(r['right'],e['args'])]
            pairs=[(x,y) for x in left for y in right if x['id']!=y['id'] and x['entry']==y['entry']]
        item=dict(relation=r['id'],quoted=r['quoted'],kind=r['kind'],left_seen=len(left),bindings=[])
        for x,y in pairs:
            a=x['output'];b=y['output'] if y else r['right']
            observed=not any(isinstance(v,dict) and ('@type' in v or '@exception' in v) for v in [a,b])
            same=matches(a,b) and matches(b,a)
            item['bindings'].append(dict(ids=[x['id']]+([y['id']] if y else []),raw_equal=same if observed else None,
                agrees=(same==(r['kind']!='change')) if observed else None,assert_lines=[x['checks']]+([y['checks']] if y else [])))
        rows.append(item)
    return rows
def diagnose(k,model,trace,plans,links):
    view=[dict(id=x['id'],entry=x['entry'],args=x['args']) for x in trace['calls'] if x['case']!='import']
    if not view:return []
    linked=[dict(kind=r['kind'],basis=r['basis'],observe=r['observe'],calls=[b['ids'] for b in l['bindings']]) for r,l in zip(plans,links)]
    q="""Independently predict local behaviors from the requirement and actual input facts. You have NO oracle implementation. Consider pairs, preferably the same entry, for which one scenario's correct answer MUST be rejected by the other. Also seek specifically authorized alternatives to find overstrict checks. Missing information means UNKNOWN, not permission. Return only a JSON array of concise objects {to: receiver integer id, from: donor integer id or null, verdict: "forbid" or "allow" or "unknown", op: "return" or "raise" or "identity" or "attr" or "state", value: concrete JSON replacement (exception class name for raise, argument name for identity, property value for attr, new list/dict for state), field: name for attr/state, basis: exact excerpt, reason: justify donor AND receiver}. A forbidden exchange must specify a donor and its correct value. Omit unsupported or unknown cases. Do not guess.\n"""
    s=answer(model,q+json.dumps(dict(requirement=data[k],inputs=view,focus=linked),ensure_ascii=False))
    try:c=json.loads(s)
    except ValueError:return []
    return c if isinstance(c,list) else []
def challenge(k,env,src,trace,candidates):
    attempts=[]
    for c in candidates:
        row=dict(candidate=c,status='unknown')
        attempts.append(row)
        if not isinstance(c,dict):continue
        i,j=c.get('to'),c.get('from')
        if type(i)!=int or not 0<=i<len(trace['calls']):continue
        x=trace['calls'][i]
        if not c.get('reason') or not c.get('basis') or 'value' not in c or c.get('verdict') not in ('forbid','allow'):continue
        row['quoted']=' '.join(str(c['basis']).split()) in ' '.join(data[k]['text'].split())
        if c['verdict']=='forbid' or j is not None:
            if type(j)!=int or not 0<=j<len(trace['calls']) or i==j:continue
            y=trace['calls'][j]
            if x['entry']!=y['entry'] or x['args']==y['args']:continue
            # Check the independently proposed donor result against the observed donor.
            if c.get('op')=='return' and (y['output']!=c['value'] or type(y['output'])!=type(c['value'])):row['status']='donor mismatch';continue
            if c.get('op')=='raise' and (not isinstance(y['output'],dict) or y['output'].get('@exception')!=c['value']):row['status']='donor mismatch';continue
            if c.get('op') in ('state','attr','identity'):
                donor=y['after'] if c['op']=='state' else y['output']
                if not (c['value'] in y['identity'] if c['op']=='identity' else isinstance(donor,dict) and donor.get(c.get('field'))==c['value']):continue
        if c.get('op')=='return' and type(x['output'])==type(c['value']) and x['output']==c['value']:row['status']='unchanged';continue
        if isinstance(c['value'],dict) and any(str(a).startswith('@') for a in c['value']):continue
        if not row['quoted']:row['status']='evidence unavailable';continue
        case=x['case']
        orig=trace['outcomes'].get(case)
        if orig!='pass':row['status']='receiver not passing';continue
        other=observe(k,env,src,dict(c,args=x['args'],entry=x['entry'],case=case))
        z=next((e for e in other['calls'] if e.get('injected')),None)
        if not z:row['status']='unsupported or not reached';continue
        outcome=other['outcomes'].get(case)
        row.update(outcome=outcome,lines=z['checks'],case=case)
        if outcome=='pass':row['status']='weak' if c['verdict']=='forbid' else 'accepted'
        elif outcome in ('AssertionError','Failed'):row['status']='overstrict' if c['verdict']=='allow' else 'rejected'
        else:row['status']='inconclusive'
    return attempts
