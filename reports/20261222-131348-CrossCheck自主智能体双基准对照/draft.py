"""The agent can inspect repository examples, patch and run, or retain a draft."""
from choose import *
from tools_local import tool
import ast,json
HELPER='''
_TRACE={}
def judge(key, inputs, observable, value, predicate):
    key=str(key)
    row={'inputs':str(inputs)[:450],'observable':str(observable)[:170],'type':type(value).__name__,'tries':[]}
    _TRACE.setdefault(key,[]).append(row)
    for source,x in _TRIALS.get(key,[]):
        if type(x) is not type(value): continue
        try:row['tries'].append([source,bool(predicate(x))])
        except Exception:pass
    row['actual']=bool(predicate(value))
    assert row['actual'], key
'''
def inject(code,trials=None):
    tree=ast.parse(code)
    pos=max([0]+[n.end_lineno for n in tree.body if isinstance(n,ast.ImportFrom) and n.module=='__future__'])
    lines=code.splitlines()
    lines.insert(pos,'_TRIALS='+repr(trials or {})+'\n'+HELPER)
    return '\n'.join(lines)+'\n'

def run(k,p,code,trials=None):
    try:return tool(k,p,src=inject(code,trials))
    except SyntaxError as e:return dict(error=str(e))
    except Exception as e:return dict(unavailable=type(e).__name__)
def look(k,p,terms):
    try:return tool(k,p,terms=terms)
    except Exception as e:return dict(unavailable=type(e).__name__)

def prompt(data,d):
    protocol=('SG: provide a global callable target (may wrap real API), build_cases() yielding dictionaries with exactly args (tuple) and kwargs (dict), and check_case(case) using target(*case["args"], **case["kwargs"]) and assertions. Masked code may be missing even for valid tests, do not evade missing features.' if data['benchmark']=='SG' else
    'TE: standalone pytest test_* functions importing actual API. Base may be defective. Do not adapt expected behavior to its bugs.')
    return protocol+''' Write robust executable Python tests for the requirement. No harness tricks, source introspection, skips or external I/O. Do not reproduce the implementation. Aim for high defect detection and no false alarms. Use ordinary Python freely. For comparable observations use the provided judge(key, inputs, observable, value, predicate) as your assertion, already defined, do NOT import or define it. Example judge("u", {"x":x}, "number of rows", len(rows), lambda v: v==3). It asserts predicate(value). Use unique key per observation, actual input facts only (no expected answers), describe the observation neutrally, pure predicate on a JSON primitive or list when natural. Keep ordinary asserts for anything else. '''+('Prioritize forced wrong transfers and invariant pairs from the plan when grounded.' if d else '')
def action(k,p,n,info,d,finish=False):
    what=('Submit with KEEP or supply the complete improved Python suite.' if finish else 'Choose one tool. Reply SEARCH symbol1,symbol2 for more repository examples, KEEP to retain, or output the complete revised Python suite to execute it.')
    res=ask(p,n,prompt(info['task'],d)+what,info,False)
    if res.startswith('SEARCH ') and not finish:
        info['extra']=look(k,p,res[7:].strip().split(','))
    elif not res.startswith('KEEP'):
        try:compile(inject(res),'<suite>','exec')
        except SyntaxError as e:info['syntax']=str(e)
        else:
            if res.strip() and res!=info['code']:
                info.update(code=res,run=run(k,p,res))
    return info

def draft(job):
    k,d=job
    p=Path('.runs',k,str(d))
    if (p/'draft.json').exists():return
    if not (p/'plan.json').exists():return
    data=read('.cache/input.json')[k]
    plan=read(p/'plan.json')
    info=dict(task=data,plan=plan,examples=look(k,p,plan.get('search',[])))
    code=ask(p,2,prompt(data,d)+' Generate the full suite now.',info,False)
    info.update(code=code,run=run(k,p,code))
    save(p/'draft.json',action(k,p,3,info,d))
    print('draft',k,d,flush=True)
if __name__=='__main__':parallel(draft,18)
