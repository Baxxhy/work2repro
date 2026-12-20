"""Reconstruct all choices using stored model answers and signatures in a disposable directory."""
from judge import *
from choose import generate
from retry import retry
import contextlib,io,os,shutil,tempfile
def main():
 root=P.cwd()
 with tempfile.TemporaryDirectory() as td, contextlib.chdir(td):
  shutil.copy(root/'TE签名-12-20.json','.')
  for prefix in ['TE','SG_mlflow','SG_pandas-dev','SG_pydantic','SG_pypa']:
   db=read(root/('TE_suites.json' if prefix=='TE' else prefix+'.json'))
   marks=read(root/(prefix+'标注-12-20.json'))
   for k,r in db.items():
    r.pop('sets')
    folder=P('.jobs')/k; folder.mkdir(parents=True)
    for name,v in marks[k].items():
     if name!='extra':dump(folder/(name if name.endswith('.retry') else name+'.json'),v)
    if 'extra' in marks[k]:
     def cached(folder,stage,system,payload,parse):
      return parse(marks[k][stage]['answer'])
     retry.__globals__['ask']=cached
     retry(k,r)
     dump(folder/'extra.json',marks[k]['extra'])
   with contextlib.redirect_stdout(io.StringIO()):generate(db,prefix)
   assert read(prefix+'决策-12-20.json')==read(root/(prefix+'决策-12-20.json'))
   print('reconstructed',prefix,len(db))
   if prefix=='TE':continue
   path='Hatch同目录复跑-12-20.jsonl' if prefix=='SG_pypa' else prefix+'执行-12-20.jsonl'
   runs=0;different=[];seen=set()
   for group,result in map(json.loads,(root/path).open()):
    for version,tasks in result.items():
     runs+=1
     assert set(tasks)=={k for k in db if k.rsplit('_',1)[0]==group}
     for k,obs in tasks.items():
      seen.add(k)
      sets=read(root/(prefix+'.json'))[k]['sets']
      assert set(obs)==set(sets)
      for arm,vals in obs.items():
       assert sorted(map(int,vals))==sorted(sets[arm])
       for i,out in vals.items():
        assert not out.startswith('build:'),(k,version,arm,i,out)
        if out!=obs['All'][i]:different.append((k,version,arm,i))
   assert seen==set(db)
   print(prefix,'version runs',runs,'raw differences',len(different))
if __name__=='__main__':main()
