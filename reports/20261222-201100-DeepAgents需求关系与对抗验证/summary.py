from regression import *
from results import keys,catalog,cases,exact
import csv,re,difflib,statistics
arms=['Seed_B1','Review','D1','D2','Full']
def root(a):return Path(os.environ['O']) if a=='Previous' else Path('.')
def phase(a):return 'complete' if a=='Previous' else a
def directory(a,k):return root(a)/'.runs'/phase(a)/k
def scores(a,k):return read(root(a)/'.scores'/phase(a)/(k+'.json'))
def dump(name,z):
 with open(name+'.csv','w',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(z[0]),lineterminator='\n');w.writeheader();w.writerows(z)
def bench(k):return catalog[k]['benchmark']
def meta(k,a):
 return dict(task=k,bench=bench(k),repo=catalog[k]['repo'],arm=a)
def inspectrun(a,k):
 p=directory(a,k);audit=inspect(p);done=read(p/'done.json')
 sg=bench(k)=='SG'
 ev=list(map(json.loads,(p/'events.jsonl').open()))
 start=[e for e in ev if e['kind']=='start']
 ends={e['id']:e for e in ev if e['kind']=='end'}
 cmds=[e['inputs']['command'] for e in start if e['name']=='execute']
 reads={e['inputs']['file_path'] for e in start if e['name']=='read_file' and str(ends.get(e['id'],{}).get('output','')).startswith('@@ lines ')}
 tests={x for x in reads if re.search('/tests?/|test_|_test.py|conftest',x)}
 src={x for x in reads-tests if x.endswith('.py') and not x.startswith('/tmp/')}
 reqs=[read(f) for f in p.glob('calls/*/request.json')]
 u=collections.Counter()
 for f in p.glob('calls/*/events.jsonl'):
  for e in map(json.loads,f.open()):
   if 'usage' in e:u.update({k:v or 0 for k,v in e['usage'].items()})
 changes=[];runs=[];prev=hashlib.sha256(b'').hexdigest()
 for f in sorted(p.glob('exec/*/event.json'),key=lambda f:int(f.parent.name)):
  e=read(f);cmd=e['cmd'];out=e['stdout']+'\n'+e['stderr'];before=e.get('before',prev)
  if cmd in cmds and re.search(r'\bpytest\b|python[03.]* +/tmp/check\.py|check_case\(',cmd):
   if sg:
    real=bool(re.search(r'(?m)^\s*\d+ pass\s*$|in check_case|in <module>.*check_case|^\s*check_case\(',out)) or ('check_case(' in cmd and not e['code'] and before!=hashlib.sha256(b'').hexdigest())
   else:
    real=bool(re.search(r'\b[1-9]\d* (?:failed|passed|skipped|xfailed|xpassed)\b|::test_\S+ (?:PASSED|FAILED)',out))
   runs.append(dict(id=int(f.parent.name),sha=before,stable=before==e['sha'],rc=e['code'],real=real,start=e['start'],end=e['end'],missing='file or directory not found' in out or "No module named 'test_delivery'" in out,seen=any(q['time']>=e['end'] and any(m['role']=='tool' and m['tool_call_id'] in {ends.get(t['id'],{}).get('call_id') for t in start if t['name']=='execute' and t['inputs']['command']==cmd and t['at']<=e['start']+.02 and ends.get(t['id'],{}).get('at',0)>=e['end']} for m in q['messages']) for q in reqs)))
  if prev!=e['sha']:changes.append(e['end']);prev=e['sha']
 fail=next((r for r in runs if r['rc']),None)
 revisions=[t for t in changes[1:] if fail and t>fail['end']]
 again=[r for r in runs if revisions and r['start']>=revisions[0]]
 final=[r for r in runs if r['real'] and r['stable'] and r['sha']==done['sha'] and (not changes or r['start']>=changes[-1])]
 dst=Path('.evidence',a,k);dst.mkdir(parents=True,exist_ok=True)
 (dst/'diff').write_text(''.join(difflib.unified_diff(*[(p/(n+'.py')).read_text().splitlines(True) for n in ['draft','final']])));(dst/'runs.json').write_text(json.dumps(runs))
 return dict(**meta(k,a),status=done['status'],valid=int(done['valid']),nonempty=int(bool((p/'final.py').stat().st_size)),seconds=round(done['seconds'],2),requests=len(reqs),responses=audit['turns'],retries=audit.get('transport_failure',0),input=u['input_tokens'],output=u['output_tokens'],cache=u['cached_input_tokens'],tokens=u['input_tokens']+u['output_tokens'],tools=len(start),delegations=audit['tasks'],lost=audit['missing_results'],extra=audit['extra_results'],duplicate=audit['duplicate_ids'],source_reads=len(src),test_reads=len(tests),any_command=int(bool(runs)),commands=len(runs),ran=int(any(r['real'] for r in runs)),launch_only=int(bool(runs) and not any(r['real'] for r in runs)),missing_file=int(any(r['missing'] for r in runs)),failed=int(bool(fail)),first_failure=int(bool(runs and runs[0]['rc'])),edits=max(0,len(changes)-1),repaired_attempt=int(bool(revisions)),reran=int(any(r['real'] for r in again)),final_ran=int(bool(final)),final_seen=int(any(r['seen'] for r in final)) if a!='Previous' else None,last_hash_match=int(bool(runs and runs[-1]['stable'] and runs[-1]['sha']==done['sha'])),pending_feedback=int(any(r['rc'] and not r['seen'] for r in runs)) if a!='Previous' else None,repeated_failure=int(len(revisions)>=2 and len(again)>=2 and all(r['rc'] for r in again)),changed=int(sha(p/'draft.py')!=done['sha']),stop='exception' if done['status']!='normal' else ('no_delivery' if not (p/'final.py').stat().st_size else 'assistant_end'))
def summarize():
 out=[];tr=[];diff=[];per=[];pairs=[];total=[]
 for arm in arms:
  for k in keys:
   t=inspectrun(arm,k);tr.append(t);raw=scores(arm,k);tmp={}
   sg='__' in k;g,b,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
   for a in ['draft','final']:
    v=raw['results'][a];assert raw['sha'][a]==sha(directory(arm,k)/(a+'.py'))
    r=cases(k,arm,v);r.update(version=a,sha=raw['sha'][a],ref_fail=int(bool(v[g]['tests']) and any(x not in [ok,'skipped'] for x in v[g]['tests'].values())),clean_spill=int(r['clean'] and r['spill']));out.append(r);tmp[a]=r
    names=sorted(set().union(*(set(x['tests']) for x in v.values())))
    for i,n in enumerate(names or [None]):
     x,y=[v[z]['tests'].get(n,'No Result') for z in [b,g]]
     cat='No Result' if 'No Result' in (x,y) else ('Error' if 'error' in (x,y) else ('Skipped' if 'skipped' in (x,y) else (x[0].upper()+'→'+y[0].upper() if not sg else x+'→'+y)))
     per.append(dict(**meta(k,arm),version=a,index=i,case_sha256=hashlib.sha256(str(n).encode()).hexdigest(),other=x,reference=y,classification=cat,siblings=json.dumps({z:m['tests'].get(n,'No Result') for z,m in v.items() if z not in (g,b)})))
   q=dict(**meta(k,arm),changed=t['changed'])
   for field in ['collected','pair','strict','clean','hit','tests','hits']:
    for a in tmp:q[a+'_'+field]=tmp[a][field]
    q['delta_'+field]=tmp['final'][field]-tmp['draft'][field]
   diff.append(q)
 dump('trajectory_summary',tr);dump('results',out);dump('draft_final_comparison',diff);dump('testcase_results',per)
 for a in arms:Path(a+'.json').write_text(json.dumps([r for r in out if r['arm']==a],indent=1))
 for b in ['SG','TE']:
  def pick(a,v='final'):return [r for r in out if r['bench']==b and r['arm']==a and r['version']==v]
  for a in arms:
   rr=[dict(r,**t) for r,t in zip(pick(a),[t for t in tr if t['bench']==b and t['arm']==a])]
   z=dict(bench=b,arm=a,n=len(rr))
   for h in rr[0]:
    if h in ('final_seen','pending_feedback') or type(rr[0][h]) in (float,int):
     z[h]=round(sum(r[h] for r in rr),2) if rr[0][h]!=None else None
   for h in ['requests','tools','seconds','tokens','tests']:z['avg_'+h]=round(z[h]/len(rr),2)
   total.append(z)
   print(b,a,*(z[h] for h in 'valid collected pair clean hit strict ran final_ran final_seen failed repaired_attempt reran retries'.split()))
  for a,c in [(x,y) for x in arms for y in arms if arms.index(x)<arms.index(y)]+[(x,x) for x in arms]:
   for field in ['clean','hit','strict','pair']:
    x=pick(a,'draft' if a==c else 'final');y=pick(c);delta=[j[field]-i[field] for i,j in zip(x,y)]
    win=delta.count(1);loss=delta.count(-1)
    pairs.append(dict(bench=b,source=a+('_draft' if a==c else ''),dest=c,metric=field,wins=win,losses=loss,ties=len(x)-win-loss,net=win-loss,delta_pp=5*(win-loss),exact_p=exact(win,loss),gain_ids=' '.join(r['task'] for r,v in zip(x,delta) if v==1),loss_ids=' '.join(r['task'] for r,v in zip(x,delta) if v==-1)))
 dump('paired_comparison',pairs);dump('summary',total)
if __name__=='__main__':summarize()

