"""Verify the shared evidence using only Python's standard library."""
from pathlib import Path
import hashlib,json,csv,re
from collections import Counter
root=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
def check(cond,*details):
 if not cond:raise ValueError(details)
def main():
 original=None
 for host in ['qmx','4x3090','local']:
  folder=root/'evidence'/host
  meta=read(folder/'verification.json')
  revision=read(folder/'entry_revision.json')
  copies={'local':3,'qmx':4,'4x3090':5}[host]
  check(revision['guard_copies']==copies and revision['matching_ids']==725*copies and revision['rejected_ids']==4*copies,host,'guards')
  pre=revision['preflight']
  check(pre['host']==host and pre['checked']==725 and not pre['issues'],host,'revised preflight')
  check(re.fullmatch('[a-f0-9]{64}',revision['manifest_sha256']),host,'manifest')
  check(len(revision['host_http'])==6,host,'host HTTP')
  check(len(revision['commands'])=={'local':1,'qmx':3,'4x3090':2}[host] and all(n==22 and 0<=a<=n for n,a in revision['commands'].values()),host,'Sphinx commands')
  samples=revision['samples']
  named=samples['named_output']
  target='tests/test_ext_viewcode.py::test_viewcode_epub_default'
  check(named['resolved'] and named['added_f2p']==1 and named['tests_pred']['FAIL_TO_PASS']==[target],host,'SWT named output')
  if host=='4x3090':
   old=samples['original_output']
   check(not old['resolved'] and old['tests_pred']['UNMATCHED']==[target],host,'SWT original')
   tdd=samples['pylint-dev__pylint-4661']
   check(tdd['resolved'] and tdd['total_changed']==15 and tdd['total_missed']==1,host,'TDD')
  for label in ('named_output','original_output') if host=='4x3090' else ('named_output',):
   states=samples[label]['states']
   check(len(states)==6,host,label)
   for key,expect in zip(('base_pre','base_post','gold_pre','gold_post','pred_pre__audit','pred_post__audit'),[(3,0),(3,0),(4,1),(5,0),(4,1),(5,0)]):
    st=states[key]
    check((st['passed'],st['failed'])==expect and re.fullmatch('[a-f0-9]{64}',st['sha256']),host,key)
  counts=Counter()
  targets=read(folder/'targets.json')
  data=list(csv.DictReader((folder/'cases.csv').open()))
  check(len(data)==len(targets)==725,host,'row count')
  check(Counter(r['ds'] for r in data)==dict(tdd=449,swt=276),host,'datasets')
  check(meta['preflight']['checked']==725 and not meta['preflight']['issues'],host,'preflight')
  check(meta['tdd_sample']['resolved'] and meta['swt_sample']['resolved'],host,'official samples')
  cases={}
  for r in data:
   k=r['ds']+'_'+r['id'];t=targets[k];c=t['category']
   check(k not in cases and r['host']==host and c==r['category'] and r['check']=='ok',host,k)
   check(r['image'].startswith('sha256:') and len(r['image'])==71,k)
   check(r['tag'].startswith('sweb.eval.' if r['ds']=='tdd' else 'exec.eval.'),host,k,'image namespace')
   check(hashlib.sha256(r['base'].encode()).hexdigest()==r['base_commit_sha256'],k,'commit')
   for field in ('hash_before','hash_after','check_sha256','trial_sha256','patch_sha256','test_patch_sha256'):
    check(re.fullmatch('[a-f0-9]{64}',r[field]),host,k,field)
   check(len(t['matched'])==int(r['matches']) and len(t['expected'])==int(r['targets']),k,'target count')
   if c in ('target_transition','partial_prepassed'):
    check((r['before'],r['after'])==('1','0') and t['matched'],host,k,'exit status')
    if r['ds']=='swt':
     check(set(t['matched'])|set(t['prepassed'])==set(t['expected']),host,k,'SWT coverage')
     check((c=='partial_prepassed')==bool(t['prepassed']),host,k,'SWT split')
    else:
     check(any(m.split('::')[-1].split('[')[0].split(' ')[0] in t['expected'] for m in t['matched']),host,k,'TDD target')
   elif c=='network_dependent':
    check(k=='tdd_sphinx-doc__sphinx-7985' and r['after']=='1' and r['independent_local_file_check']=='1 -> 0',host,k)
   else:
    check(c in ('system_check_before','import_before') and r['before'] in ('1','2') and r['after']=='0',host,k)
   cases[k]=(r['base'],r['patch_sha256'],r['test_patch_sha256'],c)
   counts[c]+=1
  check(counts==meta['counts'],host,'counts')
  if original is None:original=cases;reference_targets=targets
  check(reference_targets==targets,host,"target identities")
  check(original==cases,host,'cross-host case mismatch')
  probes=read(folder/'deployment.json')
  check(len(probes)==12 and all(k in cases and v['status']=='target_transition' and v['matched'] for k,v in probes.items()),host,'deployed probes')
  live=read(folder/'live.json')
  check(live['preflight']==pre and live['manifest_sha256']==revision['manifest_sha256'],host,'final preflight')
  check(live['host']==host and live['ds']=='tdd' and live['id']=='sphinx-doc__sphinx-7985',host,'live identity')
  check(live['status']=='target_transition' and live['unresolved_reference_warning'],host,'live status')
  r=next(r for r in data if r['ds']=='tdd' and r['id']==live['id'])
  check(live['image']==r['image'] and live['tag']==r['tag'] and live['offline_after_sha256']==r['hash_after'],host,'live source')
  for field in ('base_commit','patch','test_patch'):
   check(live['hashes'][field]==r[field+'_sha256'],host,field)
  for name in (['live_worker.py','check_all.sh','live_pair.py','link_live.py'] if host=='local' else ['live_worker.py']):
   check(live['deployed'][name]==hashlib.sha256((root/'scripts/live7985'/name).read_bytes()).hexdigest(),host,name)
  expected=targets['tdd_'+live['id']]['expected']
  for trial in (live['initial_live'],live):
   for phase in ('before','after'):
    obs=trial[phase]
    check(re.fullmatch('[0-9a-f]{64}',obs['sha256']) and obs['exit']==int(phase=='before'),host,phase)
    check(obs['tests']=={n:'FAILED' if phase=='before' and n!='test_defaults_json' else 'PASSED' for n in expected},host,phase)
   check(sum(v=='FAILED' for v in trial['before']['tests'].values())==2,host,'two targets')
  final=Counter((r['ds'],'target_transition' if r['category']=='network_dependent' else r['category']) for r in data)
  check(final=={('tdd','target_transition'):447,('swt','target_transition'):257,('swt','partial_prepassed'):18,('swt','system_check_before'):1,('tdd','import_before'):2},host,'live totals')
  check(sum(r['after']=='0' for r in data)==724 and live['after']['exit']==0,host,'after')
  gate=read(folder/'automatic.json')
  check(gate['host']==host and gate['positive']==copies*725 and gate['copies']==copies,host,'active checks')
  check(gate['negative']=={k:copies*2 for k in ('base_commit','commit','duplicate_task','image','missing_task','missing_wheel','patch','same_size_restored_mtime','test_patch')},host,'negative tests')
  check(gate['generation']==(1 if host=='local' else 3),host,'generation scripts')
  for ds in ('tdd','swt'):
   check(len({x[0] for x in gate['cli'] if x[1:]==[ds,'rejected']})==gate['generation'],host,'CLI',ds)
  check(gate['tdd_config']==[449]*(1 if host=='qmx' else 2),host,'TDD configs')
  check(gate['swt_config']==[276]*len(revision['commands']),host,'SWT configs')
  raw=gate['raw']
  current=gate['live']
  check(current['preflight']==pre and current['host']==host and current['status']=='target_transition',host,'last preflight')
  check(current['manifest_sha256']==raw['manifest_sha256']==gate['manifest_sha256'],host,'last manifest')
  check(current['image']==live['image'] and current['hashes']==live['hashes'],host,'pinned image')
  for phase in ('before','after'):
   check(current[phase]['tests']==live[phase]['tests'] and current[phase]['exit']==live[phase]['exit'],host,phase)
  pairs={}
  for row in data:
   k=row['ds']+'_'+row['id']
   digests=[current[t]['sha256'] if k=='tdd_sphinx-doc__sphinx-7985' else row['hash_'+t] for t in ('before','after')]
   pairs[k]=[row['image'],{n:row[n+'_sha256'] for n in ('base_commit','patch','test_patch')},digests]
  check(raw['logs']==1450 and raw['pairs']==725 and hashlib.sha256(json.dumps(pairs,sort_keys=True).encode()).hexdigest()==raw['pair_digest'],host,'raw verification')
  t=gate['samples']['tdd']
  check(t['resolved'] and t['total_changed']==15 and t['total_missed']==1,host,'final TDD')
  check(set(t['test_before_patch'].values())=={'FAILED'} and set(t['test_after_patch'].values())=={'PASSED'},host,'TDD result')
  sw=gate['samples']['named_output']
  check(sw['resolved'] and sw['tests_pred']['FAIL_TO_PASS']==[target] and len(sw['states'])==6,host,'final SWT')
  for k,v in named['states'].items():
   check(all(sw['states'][k][n]==v[n] for n in ('failed','passed')),host,k,'final SWT counts')
  print(host,'offline',dict(counts),'with live 7985: 725/725 after, 704 strict, 18 partial, 3 setup')
 print('verified 2175 records and 36 dependency probes, 8700 simulated matches, 48 rejections and 3 named SWT reports')
 print('verified 4350 raw log digests, 216 simulated errors, 14 CLI rejections and 6 final sample reports')
if __name__=='__main__':main()
