from pathlib import Path as P
import json,zipfile,sys,csv,collections
def select(z):
 rows=json.load(open('data.json'))
 index={(rows[i]['repo'],str(rows[i]['pull_number']),test):f'{i:04d}-{j:03d}' for i,j,test,_ in json.load(open('tasks.json'))}
 with zipfile.ZipFile(z) as arc:
  assert arc.testzip() is None
  tasks=[(index[r,p,t],v,r,p,t) for v,file in enumerate(sorted(f for f in arc.namelist() if f.endswith('.json')),1) for r,prs in json.loads(arc.read(file)).items() for p,tests in prs.items() for t in tests]
 assert len(tasks)==len(set(x[0] for x in tasks))==517 and len({x[2:4] for x in tasks})==330
 return sorted(tasks)
if __name__=='__main__':
 tasks=select(sys.argv[1])
 ids={x[0] for x in tasks}
 tab=[r for r in csv.DictReader(open(sys.argv[2])) if r['task'] in ids]
 print(collections.Counter((r['status'],r['retry_group']) for r in tab))
 for r in tab:
  if r['status']!='baseline': print(*(r[k] for k in ('task','project','status','retry_group','blocker')))
