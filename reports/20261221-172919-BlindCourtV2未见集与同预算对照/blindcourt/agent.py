from .roles import SPEC,REVIEW,FIX,FORMAT,SG,TE,PROBE,REPAIR
from .matrix import matrix,certify,compile_spec,query,z
from .ledger import check_case,assemble,label,merge,tree
import ast

def plan(ask,data,without=False):
    text=data['requirement']
    spec=ask(SPEC,data)
    if without:return spec,dict(rows=[],complete=False,issues=['ablation'])
    sent=False
    try:
        table=matrix(spec,text)
        questions=[dict(input=q['input'],result=q['result']) for q in table['questions']]
        sent=True
        reply=ask(REVIEW,dict(requirement=text,P=spec['P'],Q=spec['Q'],questions=questions))
        p,q,d,rules,laws,phi=compile_spec(spec,text)
        issues=list(reply.get('issues',[]))+table['issues']
        reviewed=set()
        answers=[a for a in reply.get('answers',[]) if isinstance(a,dict) and type(a.get('index'))==int]
        ids={a['index'] for a in answers}
        offset=int(ids==set(range(1,len(questions)+1)))
        for a in answers:
            i=a['index']-offset
            if not 0<=i<len(questions):continue
            r=questions[i]
            vals={**r['input'],**r['result']}
            allowed=query(d,phi,*[v==vals[k] for k,v in {**p,**q}.items()]) is not None
            if not a.get('quote') or a['quote'] not in text:continue
            reviewed.add(i)
            if (a['verdict']=='allowed' and not allowed) or (a['verdict']=='forbidden' and allowed):issues.append([r,a])
        table['reviewed']=len(reviewed)
        if not issues:return spec,table
    except Exception as exc:
        issues=[str(exc)[:180]]
        if not sent and isinstance(spec.get('P'),dict) and isinstance(spec.get('Q'),dict):
            # Still blind when no consistent matrix can be formed.
            reply=ask(REVIEW+' List feasibility and ambiguity issues for these input and output meanings.',dict(requirement=text,P=spec['P'],Q=spec['Q'],questions=[]))
            issues.extend(reply.get('issues') or [])
    fixed=ask(FIX+SPEC,dict(**data,spec=spec,issues=issues))
    try:return fixed,dict(matrix(fixed,text),corrected=True)
    except Exception:
        try:return spec,dict(matrix(spec,text),unverified=issues)
        except Exception:return {},dict(rows=[],complete=False,issues=issues)

def valid_probe(spec,text,candidates):
    for b in candidates:
        try:
            if certify(spec,text,b['x'],b['good'],b['bad'],b['rule']):
                compile(b['source'],'<probe>','exec')
                yield b
        except Exception:continue

def violation(spec,text,c,r):
    try:
        p,q,d,rules,_,phi=compile_spec(spec,text)
        return not r['invalid'] and any(set(o)==set(q) and query(d,phi,*[v==c['x'][k] for k,v in p.items()],*[v==o[k] for k,v in q.items()]) is None for o in r['observed'])
    except Exception:return False

def run(budget,data,sg,execute,arm='full',smoke=False):
    baseline=arm=='codex'
    pure=arm=='blackbox'
    aware=not sg and not pure
    challenge=not baseline and arm!='no_probe'
    split=not baseline and arm!='no_ledger'
    text=data['requirement']
    ask=budget.ask
    spec,table=({},dict(rows=[],complete=False)) if baseline else plan(ask,data,arm=='no_matrix')
    template=FORMAT+(SG if sg else TE)
    if baseline:template=template.replace('When a specification is given cover each matrix state with its active rule(s), avoid undefined inputs, assert the final required outcome.','')
    inputs=dict(**data,spec=spec,matrix=table['rows'])
    draft=ask(template,inputs)
    probes=[]
    if challenge and spec:
        requests=[dict(x=c.get('x'),rule=c.get('rule'),entry=c.get('entry',0)) for c in draft.get('cases',[]) if isinstance(c,dict)]
        batch=ask(PROBE,dict(**inputs,requested_states=requests))
        probes=list(valid_probe(spec,text,batch.get('probes') or []))
    pre='';cases={};states={};history=[];explore=[];first='';accepted=0
    def assess(prefix,group):
        if not group:return {}
        code=assemble(prefix,list(group.values()),sg)
        params=dict(code=code,monitor=True,pure=pure)
        jobs={} if pure else {'real':dict(**params,mode='real')}
        targets={}
        for idx,c in enumerate(group.values()):
            b=next((b for b in probes if b['x']==c.get('x') and b['rule']==c.get('rule') and b.get('entry',0)==c.get('entry',0)),None)
            if b is None:continue
            n=probes.index(b);targets[c['id']]=str(n)
            for m in (['good','bad','observe'] if aware else ['good','bad']):
                jobs[str(n)+m]=dict(**params,mode=m,probe=b)
        results=execute(jobs) if jobs else {}
        observed={}
        for i,c in enumerate(group.values()):
            name=c['id'];key=str(i) if sg else name
            obs={}
            for m in ('real','good','bad','observe'):
                res=results.get('real' if m=='real' else targets.get(name,'?')+m,{})
                if key in res.get('items',{}):obs[m]=res['items'][key]
                elif res.get('collection'):obs[m]=dict(status='error',error=res['collection'][0])
            obs['violation']=violation(spec,text,c,obs.get('observe',{}))
            obs['label']=label(obs,aware)
            observed[name]=obs
        return observed
    while True:
        proposed={}
        prefix=draft.get('pre','')
        try:
            nodes=tree(prefix)
            if any(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for n in nodes.body):raise ValueError()
        except Exception:prefix=pre
        if split and any(v['label'] in ('Protected-F2P','Verified') for v in states.values()):prefix=pre
        for c in draft.get('cases') or []:
            try:
                check_case(c,sg,text,spec or None)
                assemble(prefix,[c],sg)
                proposed[c['id']]=c
            except Exception as exc:explore.append(dict(case=c,reason=str(exc)[:100]))
        if split and cases:
            proposed={**cases,**proposed}
            for k in cases:
                if states[k]['label'] in ('Protected-F2P','Verified'):proposed[k]=cases[k]
        trial=assess(prefix,proposed)
        history.append(trial)
        if not cases or not split:
            if proposed:cases,states,pre=proposed,trial,prefix
        else:
            # Replay each candidate in isolation from other edits, keeping every locked test.
            for k,c in proposed.items():
                if c==cases.get(k) and prefix==pre:continue
                before=states.get(k,{}).get('label')
                after=trial[k]['label']
                if arm=='no_probe':
                    if after in ('Broken-Setup','Unreached-Target'):continue
                elif merge(cases.get(k),c,before,after)!=c:continue
                candidate={**cases,k:c}
                ev=assess(prefix,candidate)
                if any(ev[j]['label']!=r['label'] for j,r in states.items() if r['label'] in ('Protected-F2P','Verified')):continue
                if ev[k]['label']!=after:continue
                cases,states,pre=candidate,ev,prefix
                if after in ('Protected-F2P','Verified') and before not in ('Verified','Protected-F2P'):accepted+=1
        if len(history)==1 and cases:first=assemble(pre,list(cases.values()),sg)
        if smoke or budget.n>=6:break
        missing=[x for row in table['rows'] for x in row['states'] if not any(c.get('x')==x for c in cases.values())]
        if split and cases and not missing and all(v['label'] in ('Protected-F2P','Verified') for v in states.values()):break
        draft=ask(REPAIR+template,dict(**inputs,pre=pre,cases=list(cases.values()),ledger=states,missing=missing,invalid=explore[-5:]))
    if split and not smoke:
        for k,r in states.items():
            if r['label'] in ('Broken-Setup','Unreached-Target','Over-Constrained'):
                explore.append(dict(case=cases.pop(k),reason=r['label']))
    return dict(code=assemble(pre,list(cases.values()),sg) if cases else '',draft=first,history=history,states=states,explore=explore,table=table,spec=spec,probes=len(probes),accepted=accepted,calls=budget.n)
