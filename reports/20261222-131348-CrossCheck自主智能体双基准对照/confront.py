"""Independent answer assignment followed by native predicate replay."""
from draft import *
import copy,concurrent.futures as cf,traceback

def blind(info):
    views={}
    for key,rows in info['run'].get('trace',{}).items():
        if isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict):
            views[key]={a:rows[0].get(a) for a in ('inputs','observable','type')}
    return dict(task=info['task'],observations=views)
def pool(view,table):
    trials={}
    for key,row in view['observations'].items():
        a=table.get(key,{})
        if not isinstance(a,dict):continue
        sources=[(key,'own')]+[(str(s),'cross') for s in a.get('reject_from') or []]
        for donor,kind in sources:
            b=table.get(donor)
            if donor not in view['observations'] or not isinstance(b,dict) or 'good' not in b:continue
            if not all(anchored(view['task']['text'],t) for t in (a,b)):continue
            if kind=='cross' and (key==donor or not a.get('why') or a.get('good')==b['good']):continue
            trials.setdefault(key,[]).append([kind+':'+donor,b['good']])
        if anchored(view['task']['text'],a) and 'alternative' in a and a.get('why_alt'):
            trials.setdefault(key,[]).append(['alternative:'+key,a['alternative']])
    return trials
def replay(info,result):
    checked=[]
    for key,rows in result.get('trace',{}).items():
        old=info['run'].get('trace',{}).get(key,[])
        if len(rows)!=1 or len(old)!=1:continue
        row=rows[0]
        if not all(row.get(a)==old[0].get(a) for a in ['inputs','observable','type','actual']):continue
        for tag,passed in row['tries']:
            role,donor=tag.split(':',1)
            checked.append(dict(key=key,role=role,source=donor,accepted=passed))
    return checked

def json_call(p,n,instruction,info):
    try:return ask(p,n,instruction,info)
    except ValueError:return {}
def finish(job):
    k,d,b=job
    parent=Path('.runs',k,str(d))
    p=parent/str(b)
    if (p/'final.json').exists() or not (parent/'draft.json').exists():return
    info=read(parent/'draft.json')
    if b:
        view=blind(info)
        table=json_call(p,4,'''Independently derive local answers solely from the requirement for the observed input facts. Output {answers:{key:{good: JSON value, quote: exact contiguous excerpt, reject_from: list of OTHER keys whose good answer is compatible but positively forbidden here, why: explain exclusions, alternative: optional other definitely allowed value, why_alt: evidence}}, advice: short}. Omit unknowns and unsupported fields. Only borrow from a comparable observation. Never infer the converse from silence. When no observations suggest useful specific scenarios.''',view)
        if not isinstance(table,dict):table={}
        trials=pool(view,table.get('answers') if isinstance(table.get('answers'),dict) else {})
        rows=replay(info,run(k,p,info['code'],trials)) if trials else []
        info.update(independent=table,checked=rows,interpretation='A cross answer accepted suggests a weak check, own/alternative rejected suggests an overstrict one. Verify reasoning before editing. Look for missing inputs or lost observations.')
    else:
        info['review']=json_call(p,4,'Review this draft critically against the original requirement and execution. Derive concrete expected answers and suggest corrections to inputs, observations, assertions or setup. Return {answers:...,advice:...}.',info)
        rows=[]
    action(k,p,5,info,d)
    action(k,p,6,info,d,True)
    save(p/'final.json',info)
    print('finished',k,d,b,len(rows),flush=True)

if __name__=='__main__':
    with cf.ThreadPoolExecutor(20) as poolx:
        for f in cf.as_completed([poolx.submit(finish,(*j,b)) for j in jobs() for b in (0,1)]):
            try:f.result()
            except Exception:traceback.print_exc()
