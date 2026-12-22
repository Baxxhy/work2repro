from report import *
z=[];ids=[]
for i,k in enumerate(keys):
 for a in arms[1:]:
  p=directory(a,k)
  if not (p/'done.json').exists():continue
  r=inspectrun(a,k)
  assert read(p/'cleanup.json')['rc']==0
  assert (p/'prompt.txt').read_text()==(directory('Previous',k)/'prompt.txt').read_text()+read(Path('suffix.json'))[a]
  u=read(Path('.evidence',a,k,'runs.json'))
  final=[x for x in u if x['sha']==read(p/'done.json')['sha'] and x['real'] and x['stable']]
  r.update(index=i,final_exit0=int(r['final_ran'] and final[-1]['rc']==0),final_executed_valid=int(r['valid'] and r['final_ran']),last_failed=int(bool(u) and u[-1]['rc']!=0),final_sha=sha(p/'final.py'),draft_sha=sha(p/'draft.py'))
  z.append(r)
  if not r['valid'] or (r['any_command'] and not r['ran']):print('check',i,a,r['valid'],r['nonempty'],r['commands'],r['repaired_attempt'])
dump('interim',z)
for b in ['SG','TE']:
 tags=[k for k in keys if bench(k)==b and sum(r['task']==k for r in z)==3]
 print(b,'paired',len(tags))
 for a in arms[1:]:
  t=[r for r in z if r['bench']==b and r['arm']==a]
  print(a,len(t),'all',*(sum(r[h] for r in t) for h in 'nonempty valid any_command ran failed repaired_attempt reran final_ran final_seen final_exit0 final_executed_valid requests tools retries lost changed'.split()))
  for h in ['final_ran','final_exit0','repaired_attempt','reran','valid']:
   print(h,[r['index'] for r in t if r[h]])
print('repos',len(set(r['repo'] for r in z)))
print('interrupted',len(list(Path('.interrupted').glob('*/*/*/done.json'))))
