from .roles import SPEC,REVIEW,FIX,FORMAT,SG,TE,AUDIT,REPAIR,OBS
from .matrix import matrix,anchored,grounded,compile_spec,query,z
from .ledger import *
import ast

def plan(ask,data,without=False):
    text=data['requirement']
    def clean(obj):
        try:return anchored(obj,text)
        except Exception:return {}
    raw=ask(SPEC,data)
    spec=clean(raw)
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
            if not a.get('quote') or not grounded(a['quote'],text):continue
            reviewed.add(i)
            if (a['verdict']=='allowed' and not allowed) or (a['verdict']=='forbidden' and allowed):issues.append([r,a])
        table['reviewed']=len(reviewed)
        table['discarded']=len(raw['rules'])-len(spec['rules'])
        if not issues:return spec,table
    except Exception as exc:
        issues=[str(exc)[:180]]
        if not sent and isinstance(spec.get('P'),dict) and isinstance(spec.get('Q'),dict):
            # Still blind when no consistent matrix can be formed.
            reply=ask(REVIEW+' List feasibility and ambiguity issues for these input and output meanings.',dict(requirement=text,P=spec['P'],Q=spec['Q'],questions=[]))
            issues.extend(reply.get('issues') or [])
    fixed=clean(ask(FIX+SPEC,dict(**data,spec=spec,issues=issues)))
    try:return fixed,dict(matrix(fixed,text),corrected=True)
    except Exception:
        try:return spec,dict(matrix(spec,text),unverified=issues)
        except Exception:return {},dict(rows=[],complete=False,issues=issues)

def run(budget,data,sg,execute,arm='full',smoke=False):
    baseline=arm=='codex'
    pure=arm=='blackbox'
    masked=sg or pure
    split=not baseline and arm!='no_ledger'
    runtime=arm!='no_runtime'
    text=data['requirement']
    ask=budget.ask
    spec,table=({},dict(rows=[],complete=False)) if baseline else plan(ask,data,arm=='no_matrix')
    template=FORMAT+(SG if sg else TE)+(OBS if runtime and not baseline and not masked else '')
    inputs=dict(**data,spec=spec,matrix=table['rows'])
    first='';last='';pre='';obs='';cases={};states={};history=[];edits=[];explore=[];audit={};reviews=0
    def assess(prefix,group,observer,audited):
        code=assemble(prefix,group,sg)
        if not runtime:return {n:dict(label='Unknown') for n in group}
        params=dict(code=code,monitor=True,pure=pure,observer=observer)
        ev=execute({'real':params,**({} if baseline else {'mutate':params})})
        observed={}
        for i,(name,c) in enumerate(group.items()):
            key=str(i) if sg else name
            res=ev['real']
            r=res.get('items',{}).get(key) or dict(status='error',error=(res.get('collection') or [['CollectionError','']])[0])
            outcomes=[]
            for trial in ev.get('mutate',[]):
                o=trial.get('items',{}).get(key,{})
                if o.get('injected') and o['status']!='skip':outcomes.append(o['status']=='pass')
            a=audited.get(name,{})
            if not isinstance(a,dict):a={}
            state=label(r,c,text,spec,masked,outcomes,a.get('label')) if not baseline else 'Unknown'
            observed[name]=dict(label=state,real=r,mutations=len(outcomes),survived=sum(outcomes),audit=a)
        return observed
    prompt=template;context=inputs
    while budget.n<6:
        raw=ask(prompt,context).get('python','')
        if raw.strip()=='KEEP' and cases:break
        try:
            prefix,proposed,observer=decode(raw,sg)
            source=assemble(prefix,proposed,sg)
        except Exception as exc:
            explore.append(dict(reason=str(exc)[:150]))
            prompt=template
            context=dict(**inputs,previous_error=explore[-1],instruction='Return complete Python now, not KEEP.')
            continue
        if not first:first=source
        last=source
        if masked and not baseline and not reviews and budget.n<6:
            audit=ask(AUDIT,dict(**inputs,code=source)).get('cases',{})
            if not isinstance(audit,dict):audit={}
            reviews+=1
        if split and cases:
            for n,v in states.items():
                if v['label'] in LOCK:proposed[n]=cases[n]
            proposed={**cases,**proposed}
            if any(v['label'] in LOCK for v in states.values()):
                prefix=pre;observer=obs
            audit={n:a for n,a in audit.items() if proposed.get(n)==cases.get(n)}
        trial=assess(prefix,proposed,observer,audit)
        history.append(trial)
        if not cases or not split:
            cases,states,pre,obs=proposed,trial,prefix,observer
        elif not runtime:
            for n,c in proposed.items():
                if n not in cases or cases[n]!=c:cases[n]=c
            pre,states=prefix,trial
        else:
            for k,c in proposed.items():
                if c==cases.get(k) and prefix==pre:continue
                before=states.get(k,{}).get('label')
                if before in LOCK:continue
                selection={**cases,k:c}
                ev=trial if selection==proposed else assess(prefix,selection,observer,audit)
                after=ev[k]['label']
                if after not in GOOD or (before in GOOD and after not in LOCK):continue
                if any(ev[j]['label']!=r['label'] for j,r in states.items() if r['label'] in LOCK):continue
                edits.append([k,before,after])
                cases,states,pre,obs=selection,ev,prefix,observer
        if budget.n>=6:break
        missing=[x for row in table['rows'] for x in row['states'] if not any(c.get('x')==x for c in cases.values())]
        if split and not missing and all(v['label'] in LOCK for v in states.values()):break
        prompt=REPAIR+template
        context=dict(**inputs,previous=assemble(pre,cases,sg),ledger=states,missing=missing,errors=explore[-3:])
    final=dict(cases)
    if split:
        for k,r in states.items():
            if r['label'] in ('Broken-Setup','Unreached-Target','Over-Constrained'):
                explore.append(dict(case=final.pop(k),reason=r['label']))
    code=assemble(pre,final,sg) if final else last
    return dict(code=code,draft=first,history=history,states=states,explore=explore,table=table,spec=spec,
                accepted=len(edits),edits=edits,calls=budget.n,fallback=bool(last and not final))
