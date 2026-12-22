from pathlib import Path
import os,sys,re,json,hashlib,csv,collections
sys.path.insert(0,'deepagents_base')
from results import keys,cases,read,catalog,exact
def dump(name,rows):
 with open(('' if phase=='complete' else 'initial_')+name+'.csv','w',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
  w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def trajectory(k):
 p=Path('.runs',phase,k)
 d=read(p/'done.json')
 assert read(p/'cleanup.json')['rc']==read(p/'isolation.json')['rc']==0
 ev=list(map(json.loads,(p/'events.jsonl').read_text().splitlines()))
 tools=[e for e in ev if e['kind']=='start']
 ends={e['id']:e.get('output','') for e in ev if e['kind']=='end'}
 paths=set();commands=[]
 for t in tools:
  z=t['inputs']
  if t['name']=='read_file' and isinstance(z,dict):
   path=z['file_path']
   out=str(ends.get(t['id'],''))
   if path.endswith('.py') and not path.startswith('/tmp/') and out.startswith('@@ lines ') and not out.startswith('Error'): paths.add(path)
  if t['name']=='execute':commands.append(z['command'])
 tests={f for f in paths if re.search(r'(/tests?/|/test_|_test\.py|/conftest\.py)',f)}
 calls=list(p.glob('calls/*/result.json'));u=collections.Counter()
 for x in calls:
  conf=json.loads((x.parent/'rpc.log').read_text().splitlines()[0])
  assert conf=={'model':'gpt-6-luna','reasoningEffort':'medium'}
  u.update({a:b or 0 for a,b in read(x)['usage'].items()})
 changes=[];runs=[];prev=hashlib.sha256(b'').hexdigest()
 for e in sorted(map(read,p.glob('exec/*/event.json')),key=lambda r:r['start']):
  if e['sha']!=prev:
   changes.append(e['end']);prev=e['sha']
  if e['cmd'] in commands and re.search(r'pytest|check\.py|check_case\(',e['cmd']):runs.append(e)
 return dict(task=k,bench=catalog[k]['benchmark'],repo=catalog[k]['repo'],status=d['status'],nonempty=int(bool((p/'final.py').stat().st_size)),valid=int(d['valid']),seconds=round(d['seconds'],2),calls=len(calls),cached_turns=len(list(p.glob("calls/*/reuse"))),rpc_logs=len(list(p.glob('calls/*/rpc.log'))),max_graph_step=max(e.get('step') or 0 for e in ev),tools=len(tools),tool_errors=sum(e['kind']=='error' for e in ev),task_calls=sum(t['name']=='task' for t in tools),source_py=len(paths-tests),test_py=len(tests),executes=len(commands),runs=len(runs),failed_runs=sum(bool(e['code']) for e in runs),revisions=max(0,len(changes)-1),after_error=int(any(e['code'] and len(changes)>1 and changes[-1]>e['end'] for e in runs)),rerun=int(len(changes)>1 and any(e['start']>=changes[-1] for e in runs)),changed=int(sha(p/'draft.py')!=d['sha']),**u,cost='NA')
phase=sys.argv[1]
tr=[trajectory(k) for k in keys]
dump('trajectory_summary',tr)
def summary(rows):
 for b in ['SG','TE']:
  rr=[t for t in rows if t['bench']==b]
  print(b,{k:round(sum(r[k] for r in rr),2) for k,v in rr[0].items() if type(v) in (int,float)})
summary(tr)
if 'traj' in sys.argv:sys.exit()
groups=collections.defaultdict(dict)
for line in Path(os.environ['G'],'data/full_set.jsonl').open():
 r=json.loads(line);s=r['spec'];groups[r['instance_id']][s['spec_id']]=r.get('metadata',{}).get('preservation_probes',[])
def controls(k):
 inst,tar=k.rsplit('_',1)
 L=[]
 for name,pr in groups[inst].items():
  for p in pr:
   if name!=tar and str(p.get('spec_id'))==tar:
    L.append((-(p.get('shared_functions') or 0),-(p.get('shared_lines') or 0),name,'shared_functions' in p));break
 return [i[2] for i in sorted(L)[:3 if all(i[3] for i in L) else None]]
rows=[];pairs=[];per=[]
for k in keys:
 raw=read('.scores/'+phase+'/'+k+'.json')
 sg='__' in k
 g,b,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
 tmp={}
 for a,v in raw['results'].items():
  assert raw['sha'][a]==sha(Path('.runs',phase,k,a+'.py'))
  t=cases(k,a,v);tmp[a]=t
  names=sorted(set().union(*(set(x['tests']) for x in v.values())))
  for i,n in enumerate(names or [None]):
   x,y=[v[z]['tests'].get(n,'No Result') for z in [b,g]]
   cat='No Result' if 'No Result' in (x,y) else ('Error' if 'error' in (x,y) else ('Skipped' if 'skipped' in (x,y) else (x[0].upper()+'→'+y[0].upper() if not sg else x+'→'+y)))
   per.append(dict(task=k,arm=a,index=i,case_sha256=hashlib.sha256(str(n).encode()).hexdigest(),other=x,reference=y,classification=cat,siblings=json.dumps({z:m['tests'].get(n,'No Result') for z,m in v.items() if z not in (g,b)})))
  c=controls(k) if sg else []
  t.update(sha=raw['sha'][a],controls=len(c),control_proxy=int(t['clean'] and t['hit'] and all(v[z]['tests'] and all(x==ok for x in v[z]['tests'].values()) for z in c)) if sg else None,siblings=len(v)-2,spill_versions=sum(any(x!=ok for x in m['tests'].values()) for z,m in v.items() if z not in (g,b)))
  rows.append(t)
 q=dict(task=k,bench=t['bench'],repo=t['repo'],changed=int(raw['sha']['draft']!=raw['sha']['final']))
 for field in ['collected','pair','strict','clean','hit','tests']:
  for a in ['draft','final']:q[a+'_'+field]=tmp[a][field]
  q['delta_'+field]=tmp['final'][field]-tmp['draft'][field]
 pairs.append(q)
dump('results',rows);dump('testcase_results',per);dump('draft_final_comparison',pairs)
Path(('' if phase=='complete' else 'initial_')+'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1))
for a in ['draft','final']:summary([t for t in rows if t['arm']==a])
for i,t in enumerate(rows[1::2]):
 print(i,t['repo'],t['task'].split('_')[-1],''.join(str(t[k]) for k in ['collected','pair','clean','hit','strict','spill','entry']),t['tests'],tr[i]['runs'],tr[i]['revisions'],pairs[i]['delta_strict'])
