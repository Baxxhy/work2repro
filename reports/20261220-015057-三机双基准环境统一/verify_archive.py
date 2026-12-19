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
  print(host,len(cases),dict(counts))
 print('verified 2175 records and 36 dependency probes, 8700 simulated matches, 48 rejections and 3 named SWT reports')
if __name__=='__main__':main()
