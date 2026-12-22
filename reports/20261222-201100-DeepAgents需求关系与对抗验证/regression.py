from pathlib import Path
import sys,json,os,collections,hashlib
sys.path.insert(0,'deepagents_base')
from protocol import *
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def test():
    def msg(x,i=None):return dict(type='item.completed',item=dict(type='agent_message',id=i,text=json.dumps(dict(text='' if x else 'done',tool_calls=[dict(name=t,arguments={}) for t in x]))))
    a=msg('a','1');b=msg('b','2');d={'type':'turn.completed'}
    for events,n in [([msg('')],0),([a],1),([msg('ab')],2),([a,b],2),([a,a],1)]:
        assert len(parse(events+[d],'ab')['tool_calls'])==n
    for bad in [[a],[a,msg(''),d],[a,msg('b','1'),d]]+[[dict(item=dict(type='agent_message',text=s),type='item.completed'),d] for s in [a['item']['text']+'tail','{','', '{}','{"text":"","tool_calls":[]}']]:
        try:parse(bad,'ab')
        except ValueError:continue
        raise AssertionError
    q=dict(role='ai',calls=[{'id':'1'}]);r=dict(role='tool',tool_call_id='1',content='error');checkhistory([q,r,dict(role='ai',calls=[{'id':'2'}]),dict(r,tool_call_id='2')])
    for h in [[q],[q,r,q,r],[q,dict(r,tool_call_id='3')]]:
        try:checkhistory(h)
        except ValueError:continue
        raise AssertionError
def inspect(p):
    e=list(map(json.loads,(p/'events.jsonl').open()))
    stats=collections.Counter();ids=[];returned=set();proposed=[];inputs=[]
    for x in (p/'calls').iterdir():
        q=read(x/'request.json');h=q['messages'];inputs.append(h)
        if not (x/'result.json').exists():stats['transport_failure']+=1;continue
        r=read(x/'result.json')
        assert json.loads((x/'rpc.log').read_text().splitlines()[0])=={'model':'gpt-6-luna','reasoningEffort':'medium'}
        assert q['model']=='gpt-6-luna' and q['reasoning_effort']=='medium'
        stats['turns']+=1
        try:checkhistory(h)
        except ValueError:stats['history_error']+=1
        returned.update(m['tool_call_id'] for m in h if m['role']=='tool')
        ids.extend(c['id'] for c in r['calls']);proposed.extend(c['name'] for c in r['calls'])
        raw=list(map(json.loads,(x/'events.jsonl').open()))
        if len(raw)>2:stats['multi_message']+=1
        if len(r['calls'])>1:stats['multi_tool']+=1
        try:s=parse(raw,{t['function']['name'] for t in q['tools']})
        except json.JSONDecodeError:stats['bad_json']+=1;continue
        except ValueError:stats['ambiguous']+=1;continue
        if [c['name'] for c in s['tool_calls']]!=[c['name'] for c in r['calls']]:stats['lost_batch']+=1
    starts=[a for a in e if a['kind']=='start']
    stats.update(duplicate_ids=len(ids)-len(set(ids)),missing_results=len(set(ids)-returned),extra_results=len(returned-set(ids)),tool_count_gap=sum((collections.Counter(proposed)-collections.Counter(a['name'] for a in starts)).values()),tasks=sum(a['name']=='task' for a in starts),without_system=sum(not any(m['role']=='system' for m in h) for h in inputs))
    if (p/'done.json').exists():
        stats['empty_delivery']=int(not (p/'final.py').stat().st_size)
        assert sha(p/'final.py')==read(p/'done.json')['sha']
        for x in (p/'exec').glob('*/event.json'):assert read(x)['sha']==sha(x.parent/'test.py')
    return dict(stats)
if __name__=='__main__':
 test();o=Path(os.environ['O']);res={}
 for phase in ['formal','recovered','complete']:
    z={}
    for k in Path('sample.txt').read_text().split():
        p=o/'.runs'/phase/k;z[k]=inspect(p)
        assert read(o/'.scores'/phase/(k+'.json'))['sha']=={a:sha(p/(a+'.py')) for a in ('draft','final')}
    res[phase]=z
    print(phase,collections.Counter(t for row in z.values() for t,v in row.items() if v))
 print('extra',len([inspect(p) for p in (o/'.runs').glob('*/*') if p.parts[-2] not in res and (p/'done.json').exists() and all((x/'rpc.log').exists() for x in p.glob('calls/*')) and p.parts[-2] in ['smoke7','fixture_rpc']]))
 Path('transport_regression_results.json').write_text(json.dumps(res,indent=1))
