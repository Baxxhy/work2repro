from report import *
def replay():
 previous=Path(os.environ['O'])/'.runs'
 counts=collections.Counter();examples=collections.defaultdict(list)
 done=set()
 for f in previous.glob('*/*/calls/*/events.jsonl'):
  p=f.parent.resolve()
  if p in done or (p/'reuse').exists():continue
  done.add(p)
  req=read(p/'request.json');raw=list(map(json.loads,f.open()))
  counts['raw_turns']+=1
  try:
   parsed=parse(raw,{t['function']['name'] for t in req['tools']})
   counts['accepted']+=1
   counts['accepted_calls']+=len(parsed['tool_calls'])
   if (p/'result.json').exists():
    old=read(p/'result.json')
    ns=[(i['name'],{k:v for k,v in i['arguments'].items() if v is not None}) for i in parsed['tool_calls']]
    if ns!=[(i['name'],i['args']) for i in old['calls']]:counts['different_actions']+=1
  except (ValueError,KeyError,TypeError) as ex:counts['explicit_'+type(ex).__name__]+=1
 print('old',counts)
 return dict(counts)
def follow(p):
 z=inspect(p);calls={};returns={};ev=list(map(json.loads,(p/'events.jsonl').open()))
 for f in p.glob('calls/*/request.json'):
  q=read(f)
  for m in q['messages']:
   if m['role']=='tool':returns.setdefault(m['tool_call_id'],set()).add(str(m['content']))
  if (f.parent/'result.json').exists():
   r=read(f.parent/'result.json')
   for c in r['calls']:calls[c['id']]=c['name']
 start=collections.Counter(e.get('call_id') for e in ev if e['kind']=='start')
 ends=[e for e in ev if e['kind']=='end']
 z.update(unlinked_results=len(set(calls)-set(returns)),different_history=sum(len(v)>1 for v in returns.values()),no_start=len(set(calls)-set(start)),double_start=sum(n>1 for k,n in start.items() if k),result_gap=sum(e.get('call_id') in returns and str(e['output']) not in returns[e['call_id']] for e in ends),model_events=sum(e['kind']=='model' for e in ev))
 return z
if __name__=='__main__':
 summary=replay()
 diff={}
 for k in keys:
  old=Path(os.environ['O'])
  x,y=[old/'.runs'/n/k for n in ['formal','complete']]
  z=[cases(k,'p',read(old/'.scores'/n/(k+'.json'))['results']['final']) for n in ['formal','complete']]
  diff[k]=dict(recovered=not y.samefile(x),changed=sha(x/'final.py')!=sha(y/'final.py'),before=z[0]['strict'],after=z[1]['strict'],old_end=read(x/'done.json')['status'],empty=not bool((x/'final.py').stat().st_size))
 print('diff',collections.Counter((t['changed'],t['before'],t['after']) for t in diff.values() if t['recovered']))
 new={}
 for arm in arms[1:]:
  r={k:follow(directory(arm,k)) for k in keys if (directory(arm,k)/'done.json').exists()}
  print(arm,len(r),collections.Counter({t:sum(i.get(t,0) for i in r.values()) for t in set().union(*r.values()) if any(i.get(t) for i in r.values())}))
  new[arm]=r
 Path('protocol_summary.json').write_text(json.dumps(dict(history=summary,impact=diff,current=new),indent=1))
