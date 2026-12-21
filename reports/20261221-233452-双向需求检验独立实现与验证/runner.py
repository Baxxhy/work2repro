"""One writer, one blind reviewer. No reference versions in this process."""
import ast,concurrent.futures as futures,json,subprocess,sys
from pathlib import Path
from model import ask,save
import prompts as p
from bridge import distinguish, review, classify

# Execute only the exact predicates extracted from the candidate, in a disposable container.
PROBE="""
import json,sys
job=json.load(sys.stdin)
ns={}
exec(job['predicates'],ns)
results=[]
for w in job['witnesses']:
    try:
        decision=ns['accept_'+str(w['i'])](w['value'])
        assert type(decision)==bool
        status='allow' if decision else 'reject'
    except Exception:
        status='unknown'
    results.append(status)
print(json.dumps(results))
"""

def probes(raw,witnesses):
    if not witnesses:return []
    funcs=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name.startswith('accept_')]
    job=dict(predicates='\n'.join(map(ast.unparse,funcs)),witnesses=witnesses)
    cmd=['docker','run','--rm','--pull=never','--network=none','--read-only','--cap-drop=ALL',
         '--security-opt=no-new-privileges','--user=65534:65534','--pids-limit=32','--memory=128m',
         '--cpus=1','-i','--entrypoint','python','testexplora-runtime:py311','-I','-B','-c',PROBE]
    output=subprocess.run(cmd,input=json.dumps(job),capture_output=True,text=True,timeout=45,check=True)
    states=json.loads(output.stdout.strip().splitlines()[-1])
    return [dict(w,actual=a) for w,a in zip(witnesses,states,strict=True)]

def suite(raw,sg):
    names={n.name for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
    ids=sorted(int(n[7:]) for n in names if n.startswith('accept_') and n[7:].isdigit())
    if not ids or any(f'observe_{i}' not in names or (sg and f'make_{i}' not in names) for i in ids):
        raise ValueError('missing accept_i / observe_i / make_i')
    code=raw.rstrip()+'\n\n'
    if not sg:
        for i in ids:code+=f'def test_case_{i}():\n    assert accept_{i}(observe_{i}())\n\n'
    else:
        code+='_checks = {}\ndef build_cases():\n    cases = []\n'
        for i in ids:
            code+=f'    case = make_{i}()\n    _checks[id(case)] = (observe_{i}, accept_{i})\n    cases.append(case)\n'
        code+='    return cases\n\ndef check_case(case):\n    observe, accept = _checks[id(case)]\n    assert accept(observe(case))\n'
    compile(code,'<generated>','exec')
    return code

def decide(cases,answers):
    """Reconsider mistranslated formulas once against the independent judgments."""
    _,conflicts=review(cases,answers)
    updated=[]
    for i,c in enumerate(cases):
        alt=next((r.get('rule') for r in answers if r.get('i')==i),None)
        local=[r for r in conflicts if r['i']==i]
        if not local or not alt:continue
        candidate=dict(c,rule=alt)
        examples=[w for r in answers if r.get('i')==i for w in r.get('witnesses',[]) if w.get('verdict') in ('allow','reject')]
        if all(classify(candidate,w['value'])==w['verdict'] for w in examples):
            updated.append(dict(i=i,old=c['rule'],new=alt))
            cases[i]=candidate
    witnesses,unresolved=review(cases,answers)
    unique={(w['i'],json.dumps(w['value']),w['verdict']):w for w in witnesses}
    return dict(cases=cases,updated=updated,conflicts=conflicts,unresolved=unresolved,witnesses=list(unique.values()))

def run(task,folder,arm,call=ask,probe=probes):
    sg=task['benchmark']=='SG'
    instructions=p.FORMAT+(p.SG if sg else p.TE)
    agent=lambda step,text,info,as_json=True:call(folder,step,text,dict(requirement=task,**info),as_json)
    log={}
    if arm=='self':
        plan=agent(1,p.DIRECT,{})
        raw=agent(2,p.WRITE+instructions,dict(plan=plan),False)
        feedback=agent(3,p.CRITIQUE,dict(candidate=raw))
    else:
        cases=agent(1,p.PLAN,{})['cases']
        if not cases:raise ValueError('empty plan')
        proofs=[distinguish(c) for c in cases]
        questions=[dict(i=i,input=c['input'],observe=c['observe'],type=c['type'],
                        samples=proofs[i]['values']) for i,c in enumerate(cases)]
        answers=agent(2,p.BLIND,dict(questions=questions))['reviews']
        log=decide(cases,answers)
        log.update(differences=proofs,questions=questions,answers=answers)
        plan=[dict(i=i,**{key:c[key] for key in ('input','observe','type','rule')},
                   finding=next((a.get('finding') for a in answers if a.get('i')==i),'')) for i,c in enumerate(cases)]
        raw=agent(3,p.WRITE+instructions,dict(cases=plan),False)
        feedback={}
    def examine(src):
        try:
            code=suite(src,sg)
        except (SyntaxError,ValueError) as err:
            return '',[],str(err)
        return code,probe(src,log.get('witnesses',[])),''
    initial,old,issue=examine(raw)
    flags=[r for r in old if r['actual']!=r['verdict']]
    if arm=='full':
        feedback=dict(challenges=flags,unresolved=log['unresolved'],plan=plan)
    edited=agent(4,p.EDIT+p.WRITE+instructions,dict(candidate=raw,review=feedback,parse_issue=issue),False)
    final,new=initial,old
    note='keep'
    if edited.strip()!='KEEP':
        other,rows,error=examine(edited)
        if not other:note='parse error: '+error
        elif any(a['actual']==a['verdict'] and b['actual']!=b['verdict'] for a,b in zip(old,rows)):
            note='candidate lost a previously distinguished example'
        else:final,new,note=other,rows,'revised'
    log.update(before=old,after=new,note=note,issue=issue)
    save(folder/'audit.json',log)
    (folder/'draft.py').write_text(initial)
    (folder/'test_delivery.py').write_text(final)
    return note

def job(spec):
    name,task,arm=spec
    folder=Path('.runs',name,arm)
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'test_delivery.py').exists():return
    try:print(name,arm,run(task,folder,arm),flush=True)
    except Exception as e:print('ERROR',name,arm,repr(e)[:320],flush=True)

if __name__=='__main__':
    db=json.loads(Path(sys.argv[1]).read_text())
    jobs=[(n,t,a) for n,t in db.items() for a in ['self','full']]
    with futures.ProcessPoolExecutor(int(sys.argv[2])) as pool:list(pool.map(job,jobs))
