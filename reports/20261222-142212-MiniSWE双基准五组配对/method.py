from relations import *
def prefix(p,n,m=None):
    tools=p/'tools'/str(n)
    src=(tools/'test.py').read_text()
    if m:stats=dict(m.stats,elapsed=time.time()-m.start)
    else:
        calls=sorted((p/'calls').glob('*/request.json'),key=lambda f:int(f.parent.name))
        calls=[f for f in calls if read(f)['time']<=(tools/'event.json').stat().st_mtime]
        stats=dict(steps=len(calls),elapsed=(tools/'event.json').stat().st_mtime-read(calls[0])['time'],tokens=sum(read(f.with_name('result.json'))['tokens'] for f in calls))
    return dict(stats=stats,sha=hashlib.sha256(src.encode()).hexdigest(),tools=n,parent=p.name)
def first(p):
    if (p/'prefix.json').exists():return read(p/'prefix.json')
    return prefix(p,min(int(f.parent.name) for f in (p/'tools').glob('*/test.py') if f.read_text().strip()))
def evidence(k,env,src,plans,m=None,before=None):
    t=observe(k,env,src)
    links=join(plans,t)
    if before:
        candidates=[]
        for a in before['trials']:
            if a['status'] not in ('weak','overstrict','accepted','rejected'):continue
            c=a['candidate']
            def same(i):
                if i is None:return True
                def facts(e):return e['entry'],e['args'],e['case']
                return i<len(t['calls']) and facts(t['calls'][i])==facts(before['trace']['calls'][i])
            if same(c['to']) and same(c.get('from')):candidates.append(c)
    else:candidates=diagnose(k,m,t,plans,links) if m else []
    rows=challenge(k,env,src,t,candidates)
    return dict(trace=t,links=links,trials=rows)
def feedback(ev):
    t=ev['trace']
    return """Instrumented draft evidence (partial snapshots; missing calls may mean indirect invocation, masked code or setup error). Inspect missing pairs, compare observed quantities against the requirement. Raw equality describes whole returns only. Wrong answer surviving suggests weak checks, allowed alternative rejected suggests overconstraint. Validate assumptions. Do not blindly trust current outputs or proposals. Decide whether to revise or submit.\n"""+json.dumps(dict(links=ev['links'],trials=ev['trials'],errors=t['errors'],calls=t['calls']),ensure_ascii=False)[:14000]
class Contrast(DefaultAgent):
    checkpoint=None
    def execute_actions(self,message):
        try:out=super().execute_actions(message)
        except Submitted:
            if self.checkpoint or not self.env.last.strip():raise
            out=[]
        if self.checkpoint is None and self.env.last.strip():
            env=self.env
            save(env.folder/'prefix.json',prefix(env.folder,env.counter,self.model))
            self.checkpoint=evidence(env.k,env,env.last,self.plans)
            save(env.folder/'before.json',self.checkpoint)
            self.add_messages(dict(role='user',content=feedback(self.checkpoint)))
        return out
def run(item):
    k,arm=item
    p=Path('.runs',k,arm)
    if (p/'done.json').exists():return
    env=Repo(k,p)
    try:
        task=desc(k)
        plans=[];before=None
        if arm=='D1':
            m=Luna(p)
            plans=plan(k,env,m)
            task+='\nUse these computed contrast or exact examples if applicable. Check the cited premise; adapt to the actual API. If impossible, construct better ones.\n'+json.dumps(plans,ensure_ascii=False)
            agent=Contrast(m,env,**config(p));agent.plans=plans
        else:
            parent=p.parent/('D1' if arm in ('D1R','Full') else 'B0')
            if (parent/'plan.json').exists():plans=read(parent/'plan.json')['relations']
            if not any(f.stat().st_size for f in (parent/'tools').glob('*/test.py')):
                save(p/'inherit.json',dict(parent=parent.name,tools=0,stats=read(parent/'done.json')))
                freeze(p,env,Luna(p,{a:read(parent/'done.json')[a] for a in ('steps','elapsed','tokens')}),dict(exit_status='empty prefix'));return
            pre=first(parent)
            save(p/'inherit.json',pre)
            m=Luna(p,pre['stats'])
            src=(parent/'tools'/str(pre['tools'])/'test.py').read_text()
            assert hashlib.sha256(src.encode()).hexdigest()==pre['sha']
            materialize(env,src)
            task+='\nReview the existing first draft in /tmp/test_delivery.py. Check requirement fidelity and ability to expose bugs. Keep valuable cases. Do not remove difficult checks just to pass. Explore, run and revise as you see fit.\n'+src
            if plans:task+='\nDraft contrast plan: '+json.dumps(plans,ensure_ascii=False)
            if arm in ('Full','D2'):
                before=evidence(k,env,src,plans,m)
                save(p/'before.json',before)
                task+='\n'+feedback(before)
            agent=DefaultAgent(m,env,**config(p))
        result=agent.run(task)
        if arm=='D1':before=agent.checkpoint
        src=env.file()
        freeze(p,env,m,result)
        if before:
            post=before if (p/'done.json').exists() and read(p/'done.json')['sha']==(first(p) if arm=='D1' else pre)['sha'] else evidence(k,env,src,plans,before=before)
            save(p/'after.json',post)
    finally:env.cleanup()
if __name__=='__main__':
    check()
    for k in TASKS:assert 1<=first(Path('.runs',k,'B0'))['stats']['steps']<STEPS
    parallel(run,[(k,a) for k in TASKS for a in ('D1','B1','D2')])
    parallel(run,[(k,a) for k in TASKS if Path('.runs',k,'D1','done.json').exists() for a in ('Full','D1R')])
