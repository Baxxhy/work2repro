"""Create a small, non-source evidence package from the completed per-host checks."""
import sys,json,hashlib,gzip,csv,subprocess
from pathlib import Path
from collections import Counter
host=sys.argv[1]
subprocess.run([sys.executable,'-B','summary.py',host],check=True,stdout=subprocess.DEVNULL)
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
out=Path('evidence')/host
out.mkdir(parents=True,exist_ok=True)
t=load('targets.json')
v={x['ds']+'_'+x['id']:x for x in load('latest_review.json')}
records=list(csv.DictReader(open('cases-'+host+'.csv')))
assert len(records)==725 and len(v)==725
assert not [r for r in records if r['check']!='ok' or r['status'] in ('wrong_image','incomplete','pending','timeout','cleanup_error')]
exception={
 'tdd_pylint-dev__pylint-4551':('import_before','cannot import name \'get_annotation\''),
 'tdd_pylint-dev__pylint-4604':('import_before','cannot import name \'IS_PYPY\''),
 'swt_django__django-14672':('system_check_before',"unhashable type: 'list'"),
 'tdd_sphinx-doc__sphinx-7985':('network_dependent','google.com'),
}
detail={};counts=Counter()
for r in records:
 key=r['ds']+'_'+r['id']
 trial=v[key]
 folder=Path(r['src'])
 raw=load(folder/(key+'.json'))
 assert raw['base'][0]==0 and raw['base'][1].strip()==r['base']
 assert raw['image']==r['image'] and raw['tag']==r['tag']
 assert raw['apply_test'][0]==raw['apply_fix'][0]==0
 assert not raw.get('cleanup')
 evidence={}
 for k in ('before','after'):
  blob=gzip.open(folder/(key+'.'+k+'.gz'),'rb').read()
  assert hashlib.sha256(blob).hexdigest()==r['hash_'+k]
  if key in exception:evidence[k]=blob.decode(errors='replace')
 if key in exception:
  status,marker=exception[key]
  assert marker in evidence['before'] and int(r['before']) in (1,2),key
  if status=='network_dependent':
   assert marker in evidence['after'] and int(r['after'])==1
   other=load('linkcheck/'+key+'.json')
   assert [other[side][0] for side in ('before','after')]==[1,0]
   assert other['independent'] and other['image']==r['image']
   assert '[broken] path/to/notfound' in other['after'][1]
   r['independent_local_file_check']='1 -> 0'
  else:assert marker not in evidence['after'] and r['after']=='0'
  r['category']=status
 elif trial['status'] in ('target_transition','partial_prepassed'):
  assert trial['matched'] and r['before']=='1' and r['after']=='0'
  r['category']=trial['status']
 else:raise RuntimeError((key,trial['status']))
 r.setdefault('independent_local_file_check','')
 counts[r['category']]+=1
 r['repo']=r['id'].rsplit('-',1)[0]
 for k,h in t[key]['hashes'].items():r[k+'_sha256']=h
 c=Path('rechecks')/(key+'.json')
 if not c.exists():c=Path('checks')/(key+'.json')
 r['check_sha256']=sha(c)
 r['initial_status']=load('pairs/'+key+'.json')['status']
 r['trial_sha256']=sha(folder/(key+'.json'))
 r['loopback']=int('loopback' in raw)
 detail[key]={'category':r['category'],'matched':sorted(trial['matched']),'prepassed':sorted(trial.get('before_passed_targets',[])) if trial['status']=='partial_prepassed' else [],'expected':sorted(t[key]['names'])}
with (out/'cases.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n');w.writeheader();w.writerows(records)
(out/'targets.json').write_text(json.dumps(detail,sort_keys=True,indent=1))
pre=load('preflight.log')
assert pre['checked']==725 and not pre['issues']
official=next(Path('official_samples').glob('*/logs/run_evaluation/*/audit/*/report.json'),None)
if not official:official=next(Path('official_samples').glob('logs/run_evaluation/*/audit/*/report.json'))
swt=next(Path('swt_samples').glob('*/result.json'))
td=next(iter(load(official).values()))
sw=load(swt)['astropy__astropy-12907']
assert td['resolved'] and sw['resolved']
print(host,dict(counts),len(detail))
(out/'verification.json').write_text(json.dumps(dict(host=host,counts=counts,preflight=pre,tdd_sample={'id':'pylint-dev__pylint-4661','resolved':td['resolved'],'coverage':td['cov_score'],'report_sha256':sha(official)},swt_sample={'id':'astropy__astropy-12907','resolved':sw['resolved'],'report_sha256':sha(swt)},manifest_digest=sha(Path.home()/'Baxxhy/BugReproduce/bench_preflight/bench_manifest.json')),sort_keys=True,indent=2))
