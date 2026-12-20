"""Verify the independent per-host ledgers and generate public aggregate and row-level tables."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,hashlib
hosts=['local','4x3090','qmx']
rows=[]
summary={}
diffs=[]
byproject=Counter()
for ds,n in [('tdd',449),('swt',276)]:
 ref={}
 for h in hosts:
  table=json.loads(Path(h+'_'+ds+'_joined.json').read_bytes())
  assert len(table)==n,(ds,h,len(table))
  if ref:assert ref.keys()==table.keys()
  else:ref=table
  containers=set()
  total=0
  for i,r in sorted(table.items()):
   assert r['hashes']==ref[i]['hashes'] and r['resolved'] is True and len(r['report_sha256'])==64,(i,h)
   assert not r['flags'],(i,h,r['flags'])
   states=r['states']
   assert len(states)==(3 if ds=='tdd' else 6),(i,h,states.keys())
   for k,v in states.items():
    assert v.get('log_sha256')
    if k=='gold_initial':continue
    assert v.get('size',0)>0 and v.get('sha256'),(i,h,k)
    assert not set(v['flags']) & {'installer','build_setuptools','space','missing_program','missing_coverage','external_tool','patch_conflict'},(i,h,k,v['flags'])
    if ds=='swt':
     assert v['container_digest'] not in containers
     containers.add(v['container_digest'])
     if v.get('audit_reason'):
      assert i.split('-')[-1] in ('10924','12113','12915','13448') and k in ('base_pre','base_post') and v['audit_reason']=='dependency_import_failure_before_collection',(h,i,k,v)
    else:
     assert v.get('coverage_sha256')
   if ds=='tdd':
    assert r['selection_sha256']==ref[i]['selection_sha256'],(h,i)
    assert r['final_score']>0
    total+=r['final_score']
    metrics=['final_score','total_missed','total_changed','selection_sha256']
   else:
    assert r['patch_successfully_applied'] and r['added_f2p']>0,(h,i)
    assert r['coverage_pred'] is not None or i.endswith(('-11049','-12497')),(h,i)
    metrics=['added_f2p','coverage_pred','coverage_delta_pred','transitions']
   for key in metrics:
    if ref[i][key]!=r[key]:diffs.append([ds,h,i,key,ref[i][key],r[key]])
   project=i.rsplit('-',1)[0]
   byproject[ds,h,project]+=1
   rows.append([ds,h,project,i,r['run'],r['resolved'],r.get('final_score'),r.get('added_f2p'),r.get('coverage_pred'),r.get('transitions',{}).get('FAIL_TO_FAIL'),r.get('transitions',{}).get('PASS_TO_FAIL'),r['report_sha256']])
  stats={'n':n,'resolved':n,'runs':Counter(r['run'] for r in table.values())}
  if ds=='tdd':stats.update(score=total/n)
  else:
   stats.update(states=len(containers),nonempty_coverage=sum(r['coverage_pred']!=None for r in table.values()),fail_to_fail=sum(r['transitions']['FAIL_TO_FAIL']>0 for r in table.values()),pass_to_fail=sum(r['transitions']['PASS_TO_FAIL']>0 for r in table.values()))
  summary[ds+'_'+h]=stats
  print(ds,h,{k:v for k,v in stats.items() if k!='runs'})
def tableout(name,cols,values):
 with open(name,'w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(cols.split());w.writerows(values)
assert len(rows)==2175
tableout('cases.csv','dataset host project instance_id run resolved final_score added_f2p coverage_pred fail_to_fail pass_to_fail report_sha256',rows)
tableout('projects.csv','dataset host project n',[(*k,v) for k,v in sorted(byproject.items())])
tableout('differences.csv','dataset host instance_id metric local_value host_value',diffs)
Path('summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(Counter((x[0],x[1],x[3]) for x in diffs))
