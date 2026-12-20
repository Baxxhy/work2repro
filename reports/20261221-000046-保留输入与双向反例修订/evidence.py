from prepare import *
from score import save
import csv,collections
def main():
 syntactic=[]
 for ds in ['TE','SG','Extra']:
  vals=load(ds+'-calls.json')
  for k,x in vals.items():
   for t in x['hidden_alignment' if ds=='Extra' else 'alignment']['checks']:
    if 'phi' not in t:continue
    norm=lambda s:ast.dump(ast.parse(s,mode='eval'))
    syntactic.append(dict(ds=ds,k=k,line=t['line'],phi=t['phi'],requirement=t['req'],same=int(norm(t['phi'])==norm(t['req']))))
  ss=[v for v in syntactic if v['ds']==ds]
  print(ds,'AST identical',sum(v['same'] for v in ss),'of',len(ss))
 save('谓词对照',syntactic)
 t=load('TE-suites.json');sample=load('样本-12-21.json')
 assert len(set(v['repo'] for v in sample.values()))==13
 assert not set(load('排除清单-12-21.json')['repos'])&{v['repo'] for v in sample.values()}
 tt=list(csv.DictReader(open('逐例-12-21.csv')))
 old={(r['task'],r['id']):r['observation'] for r in tt if r['arm']=='Original'}
 for a in ['Self','Checklist','Formal']:
  print('observations changed',a,sum(old[r['task'],r['id']]!=r['observation'] for r in tt if r['arm']==a))
 hist=load('历史核对-12-21.json')
 assert all(old[k,str(i)]==v[0] for k,y in hist['TE'].items() for i,v in enumerate(y,1))
 strict={v['task']:int(v['strict']) for v in csv.DictReader(open('逐任务-12-21.csv')) if v['arm']=='Original'}
 assert all(strict[k]==v[0] for k,v in hist['SG'].items())
 assert all(t[k]['ids']==db[k]['ids'] for k in t)
 assert all(len({q for q in p['variants'].values()})>=1 and p['variants']['Formal']==p['variants']['Checklist'] for ds in ['TE','SG'] for p in load(ds+'-suites.json').values())
 assert len(old)==159 and len(tt)==636
 sg=load('SG-calls.json')
 sgrows=[]
 for group,s in map(json.loads,open('SG各版本-12-21.jsonl')):
  for k,x in s['gold'].items():
   for j,v in enumerate(x['Original'],1):
    if v[0]=='pass':continue
    lines=v[2];modeled=[m['line'] for m in sg[k]['alignment']['checks'] if 'phi' in m]
    sgrows.append(dict(task=k,idx=j,kind=v[1],lines=str(lines),modeled=str(modeled),overlap=int(bool(set(lines)&set(modeled))),statement=db[k]['code'].splitlines()[lines[-1]-1].strip() if lines else ''))
 print('SG correct version failures',len(sgrows),'line overlaps',sum(v['overlap'] for v in sgrows))
 save('SG正确版失败',sgrows)
 print('history matched and all observations present')
if __name__=='__main__':main()
