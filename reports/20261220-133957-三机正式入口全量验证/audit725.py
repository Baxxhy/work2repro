"""Audit completed official CLI workspaces. Do not edit test results or recompute scores."""
import sys,os,csv,hashlib,gzip,json,re,collections,time
from pathlib import Path
home=Path.home()/'Baxxhy/BugReproduce'
mp=home/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_text())
host=m['host']
root=Path('evidence')/host
root.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def put(p,x):
 t=p.with_suffix('.partial')
 t.write_text(json.dumps(x,sort_keys=True,indent=1)+'\n')
 t.replace(p)
def summarize(d):
 job=read(d/'job.json')
 ds=d.name.split('_')[2]
 base=d/('logs/run_evaluation' if ds=='tdd' else 'run_instance_swt_logs')
 pred=read(d/'predictions.json')
 assert job['count']==len(pred)==len({x['instance_id'] for x in pred})
 data={x['instance_id']:x for x in read(home/m['datasets'][ds])}
 result=dict(host=host,run=d.name,ds=ds,count=len(pred),manifest=job['manifest'],start=job['start'],exit=read(d/'exit.json') if (d/'exit.json').exists() else {'interrupted':True},boot=read(d/'boot.ok')['run'],predictions_sha256=sha((d/'predictions.json').read_bytes()),cli_sha256=sha((d/'cli.log').read_bytes()),rows={})
 assert result['boot']==d.name
 report=(d/('predictions.json.'+d.name+'.json')) if ds=='tdd' else d/'evaluation_results'/('reference.'+d.name+'.json')
 if report.exists():
  agg=read(report)
  result['aggregate']={k:agg.get(k) for k in ['total_instances','resolved_instances','unresolved_instances','error_instances','completed_instances','resolved_ids','unresolved_ids','error_ids','completed_ids','final_score','Mean coverage','Mean coverage delta']}
  result['aggregate_sha256']=sha(report.read_bytes())
 if d.name.endswith('_swt_r1'):
  ids=set(Path('swt_done.txt').read_text().split())
  assert report.exists() and ids==set(agg['resolved_ids']+agg['unresolved_ids']+agg['error_ids'])
  pred=[r for r in pred if r['instance_id'] in ids]
  result['scored_subset']=len(pred)
 for row in pred:
  i=row['instance_id'];entry=m['cases'][ds][i]
  assert row['model_patch']==data[i]['test_patch']
  assert entry['hashes']=={k:sha(data[i][k].encode()) for k in ('patch','test_patch','base_commit')}
  if ds=='tdd':
   states={k:base/d.name/k/i for k in ['gold_initial','gold_before','gold']}
   rp=states['gold']/'report.json'
  else:
   states={k:base/d.name/k/i for k in ['pred_pre__reference','pred_post__reference']}
   for k in ('gold_pre','gold_post','base_pre','base_post'):
    paths=list((base/k/i).glob('*/test_output.txt'))
    assert len(paths)<=1
    if paths:states[k]=paths[0].parent
   rp=base/d.name/'reference'/i/'report.json'
  if ds=='tdd' and not rp.exists() and not (d/'exit.json').exists():continue
  rec=dict(image=entry['image'],hashes=entry['hashes'],states={},flags=[],resolved=None)
  result['rows'][i]=rec
  if rp.exists():
   r=read(rp)[i]
   rec['resolved']=r['resolved']
   rec['report_sha256']=sha(rp.read_bytes())
   if ds=='tdd':
    for key in ('cov_score','total_changed','total_missed','final_score'):rec[key]=r.get(key)
    rec['selection_sha256']=sha(json.dumps(sorted(r.get('contributing_functions') or [])).encode())
    rec['selected']=len(r.get('contributing_functions') or [])
    for phase in ('before','after'):
     tests=r.get('test_'+phase+'_patch') or {}
     rec[phase]=dict(collections.Counter(tests.values()))
     if any(tests.get(k)=='ERROR' for k in ('Could','No','Failed','Cannot')):rec['flags'].append('installer_as_test')
   else:
    for key in ('coverage_pred','coverage_delta_pred','added_f2p','patch_successfully_applied'):rec[key]=r.get(key)
    rec['transitions']={k:len(v) for k,v in (r.get('tests_pred') or {}).items()}
  for state,p in states.items():
   t=p/'test_output.txt'
   info={}
   log=p/'run_instance.log'
   if log.exists():
    rawlog=log.read_bytes()
    info['log_sha256']=sha(rawlog)
    for marker,tag in [(b'NanoCPUs can not be set','cpu_quota'),(b'UnicodeDecodeError:','decode'),(b'Command timed out','timeout'),(b'TimeoutError:','timeout'),(b'Error in evaluating model','evaluator_error'),(b'timed out after','timeout'),(b'Offline installation failed','offline_install')]:
     if marker in rawlog:rec['flags'].append(tag)
    info['affinity_confirmed']=bool(re.search(rb'Test CPU affinity \[\d+, \d+\]',rawlog))
   if t.exists():
    b=t.read_bytes()
    info['size']=len(b);info['sha256']=sha(b)
    txt=re.sub(rb'\x1b\[[0-9;]*m',b'',b).decode(errors='replace')
    flags=[]
    for pat,tag in [
      ('coverage: command not found','missing_coverage'),
      ('No matching distribution found for setuptools','build_setuptools'),
      ('No matching distribution found for','installer'),
      ('No module named','missing_import'),
      ('Failed to establish a new connection|Temporary failure in name resolution|NameResolutionError','network'),
      ('error: patch failed:|patch does not apply|patch failed to apply','patch_conflict'),
      ('command not found|cannot execute binary file','missing_program'),
      ('No space left on device|Disk quota exceeded','space'),
      ('Traceback \\(most recent call last\\):','traceback'),
      ('collected 0 items|no tests ran|Ran 0 tests','zero_collected'),
      ('latex could not be found|ghostscript not found|pdftops not found','external_tool'),
      ('No data to report|No data was collected','no_coverage')]:
     if re.search(pat,txt,re.I):flags.append(tag)
    info['flags']=flags
    if ds=='tdd':
     cp=p/'test_coverage.txt'
     if cp.exists():info['coverage_sha256']=sha(cp.read_bytes())
    else:
     fp=p/'environment_fingerprint.json'
     if fp.exists():
      v=read(fp)
      assert v['image_id']==entry['image'],(p,'wrong image')
      info['container_digest']=sha(v['container_id'].encode())
     audit=p/'execution_audit.json'
     if audit.exists():info['audit_reason']=read(audit).get('environment_failure_reason')
   if info:rec['states'][state]=info
  rec['flags']=sorted(set(rec['flags']))
 put(root/(d.name+'.json'),result)
 print(d.name,len(pred),sum(r['resolved'] is True for r in result['rows'].values()),sum(r['resolved'] is None for r in result['rows'].values()),'aggregate' in result,flush=True)
for d in sorted(Path('.').glob('all725_*')):
 if d.name.endswith(('_tdd_r1','_tdd_r2')):continue
 if d.name.endswith('_swt_r1') and not (d/'evaluation_results'/('reference.'+d.name+'.json')).exists():continue
 if not ((d/'exit.json').exists() or d.name.endswith(('_swt_r1','_tdd_r3','_tdd_dj2'))) or not (d/'boot.ok').exists() or not (d/'job.json').exists():continue
 if not (root/(d.name+'.json')).exists():summarize(d)
