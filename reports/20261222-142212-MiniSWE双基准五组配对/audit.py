"""Offline analysis only, generated test code is never imported here."""
from results import *
import re,ast
def summarize(k,a):
    p=Path('.runs',k,a);m=read(p/'done.json')
    commands=[];reads=runs=attempts=multi=errors=repairs=0
    versions=[]
    verified=0
    for f in sorted(p.glob('tools/*/event.json'),key=lambda f:int(f.parent.name)):
        ev=read(f)
        code=(f.parent/'test.py').read_text()
        if code.strip() and (not versions or versions[-1]!=code):versions.append(code)
        s=ev['command']
        commands.append(s)
        reads+=bool(re.search(r'(?m)(?:^|[;|&]\s*)\s*(?:ls|sed|grep|find|rg|head|tail|awk|pwd|cat [^><\n]+|git grep)\b|inspect\.get',s))
        run=bool(re.search(r'(?m)^\s*(?:python[\d.]*\s+(?:-m\s+pytest|(?:/tmp/)?(?:check|test_delivery)\.py)|pytest\b)',s))
        runs+=run
        submit='COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT' in s
        attempts+=submit
        result=ev.get('result') or {}
        multi+=submit and not result.get('output','').lstrip().startswith('COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')
        bad=run and bool(re.search(r'\d+ failed|Traceback \(most recent|\d+ errors?|ERROR collecting',result.get('output','')))
        if bad:errors+=1
        if errors and run and re.search(r'\d+ passed',result['output']) and not bad:repairs=1
    replies=list(p.glob('calls/*/result.json'))
    for f in replies:
        response=read(f);request=read(f.parent/'request.json')
        assert response['model']==request['model']=='gpt-6-luna' and response['effort']==request['effort']=='medium'
        assert 'model_reasoning_effort="medium"' in request['cmd']
        text=(f.parent/'stderr').read_text().split('\nuser\n')[0]
        assert 'model: gpt-6-luna' in text and 'reasoning effort: medium' in text
        verified+=1
    assert verified==m['steps']
    return dict(task=k,bench=catalog[k]['benchmark'],arm=a,steps=m['steps'],tools=m['tools'],tokens=m['tokens'],seconds=round(m['wall'],1),status=m['status'],read_commands=reads,execution_commands=runs,run_errors=errors,later_green=repairs,versions=len(versions),submit_commands=attempts,unrecognized=multi,checked_headers=verified,changed=int(len(versions)>1),environment=int((p/'env.json').exists()))
def analyze(arm):
    rows=[summarize(k,arm) for k in keys]
    write(arm+'轨迹',rows)
    for bench in ('SG','TE'):
        g=[x for x in rows if x['bench']==bench]
        print(bench,collections.Counter(r['status'] for r in g),sum(r['steps']==1 for r in g))
        print({col:(sum(bool(x[col]) for x in g),round(sum(x[col] for x in g),1)) for col in list(g[0]) if type(g[0][col]) in (int,float)})
if __name__=='__main__':
    for a in sys.argv[1:]:analyze(a)
