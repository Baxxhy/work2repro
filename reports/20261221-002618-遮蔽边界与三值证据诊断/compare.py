from diagnose import *
def sg():
 counts=read('评测标签-12-21.json')['sg'];rs=rows('遮蔽判定');out=[];details=[]
 probes={k:r for g in map(json.loads,open('SG遮蔽探针-12-21.jsonl')) for k,r in g['results']['1'].items()}
 for v in rs:
  k=v['task'];truth=counts[k];a=probes[k]
  marked=set()
  for name in set().union(*(set(q['kwargs']) for q in a['calls'])):
   obs={q['index']:type(q['kwargs'][name]).__name__ for q in a['calls'] if name in q['kwargs']}
   hist=collections.Counter(obs.values())
   if len(hist)==2 and 'list' in hist and 'str' in hist and hist['list']>=2 and hist['str']==1:
    marked.update(j for j,v in obs.items() if v=='str')
  n=truth['n']
  assert a['received']<=n
  for j in range(1,n+1):
   cause=truth['fail'].get(str(j))
   observed=any(c['index']==j for c in a['calls'])
   details.append(dict(task=k,idx=j,observed=int(observed),minority=int(j in marked),cause=cause or '',same_error=int(any(e['phase']=='check' and e['index']==j and cause and cause in [t[0] for t in e['chain']] for e in a['events']))))
  out.append(dict(task=k,group=truth['group'],n=n,failed=len(truth['fail']),mutant_line_coverage=truth['hit'],historical_mapping=truth['mapping'],candidate=a['candidate'],observed=a['received'],complete=int(a['completed']),minority=' '.join(map(str,sorted(marked))),confirmed_zero=v['zero']))
 save('SG事后核对',out);save('SG逐例',details)
 print('SG expected,failed,observed,observed_failed,matched,minority',len(details),sum(bool(r['cause']) for r in details),sum(r['observed'] for r in details),sum(r['observed'] for r in details if r['cause']),sum(r['same_error'] for r in details),sum(r['minority'] for r in details))
def te():
 label=read('评测标签-12-21.json')['te']; flags=collections.defaultdict(set); long=[]
 for v in rows('异常判定'):
  k=v['task'];i=int(v['idx'])
  flags[k,i].add('raises')
  if set(v['allowed'].split())-set(v['mentioned'].split()):flags[k,i].add('all_names')
  for a in ['condition_flag','name_flag']:
   if int(v[a]):flags[k,i].add(a)
 out=[]
 for k,r in read('te.json').items():
  for j,node in enumerate(r['ids'],1):
   s,kind=label[k][j-1];tags=flags[k,j]
   long.append(dict(task=k,idx=j,dir=s,head_kind=kind,base_fail=int(s[0]=='f'),raises=int('raises' in tags),all_names=int('all_names' in tags),name_flag=int('name_flag' in tags),condition_flag=int('condition_flag' in tags),node=node))
 for name,b in [('original',False),('raises',False),('raises',True),('all_names',False),('all_names',True),('name_flag',False),('condition_flag',False),('name_flag',True),('condition_flag',True)]:
  key=name+('_if_base_fail' if b else '')
  for k in label:
   before=[v for v in long if v['task']==k]
   removed=[v for v in before if v.get(name,0) and (not b or v['base_fail'])]
   after=[v['dir'] for v in before if v not in removed]
   cnt=collections.Counter(v['dir'] for v in removed)
   out.append(dict(method=key,task=k,n=len(before),removed=len(removed),head_fail_removed=cnt['ff']+cnt['pf'],head_pass_removed=cnt['pp']+cnt['fp'],lost_hits=cnt['fp'],did_not_raise=sum(v['head_kind']=='未抛预期异常' for v in removed),remain=len(after),bad=sum(x[-1]=='f' for x in after),fp=after.count('fp'),hit=int('fp' in after),joint=int('fp' in after and all(x[1]=='p' for x in after))))
  print(key,{x:sum(v[x] for v in out if v['method']==key) for x in list(out[-1])[2:]})
 print('TE directions',collections.Counter(v['dir'] for v in long))
 print('TE historical failures',collections.Counter(v['head_kind'] for v in long if v['dir'][-1]=='f'))
 for name in ['raises','name_flag','condition_flag']:
  print(name,collections.Counter(v['dir'] for v in long if v[name]))
 save('TE逐例',long);save('TE规则影响',out)
if __name__=='__main__':sg();te()
