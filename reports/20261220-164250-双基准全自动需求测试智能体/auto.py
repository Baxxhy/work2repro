"""Single requirement CLI and offline reconstruction."""
from audit import stage
from agent import Path,json,sha,ast,dump,draft,reviewed,validate
from logic import choose
ARMS=['review','self','rule','direct','formal']
def infer(work,text,context,compare=False):
 inp=dict(text=text,context=context)
 init,_=draft(work,inp)
 src,obs=reviewed(work,inp,init)
 contracts=stage(work,inp,src,obs,'contract')
 self_check=stage(work,inp,src,obs,'self') if compare else {n:y[1] for n,y in obs.items()}
 norm=lambda s:' '.join(s.split())
 for c in contracts.values():
  ev=norm(c.pop('evidence'));c.pop('reason',None)
  c['match']=bool(ev and ev in norm(text));c['excerpt_hash']=sha(ev)
 stages=['draft','review','contract']+(['self'] if compare else [])
 logs={}
 for a in stages:
  j=json.loads((work/(a+'.json')).read_text())
  logs[a]=[j['key'],j['history']]
 return dict(source=src,initial_sha=sha(init),self_check=self_check,contracts=contracts,logs=logs)
def build(r):
 src,obs=validate(r['source']);answers={};info={}
 for f,(names,old) in obs.items():
  answers[f],info[f]=choose(names,old,r['self_check'][f],r['contracts'][f])
 suites={}
 for arm in ARMS+['probe']:
  m=ast.parse(src)
  for f in m.body:
   if not isinstance(f,ast.FunctionDef):continue
   if arm=='probe':f.body[-1]=ast.parse('return ('+', '.join(obs[f.name][0])+',)').body[0]
   else:f.body[-1]=ast.Assert(test=ast.parse(answers[f.name][arm],mode='eval').body)
  code=ast.unparse(ast.fix_missing_locations(m))+'\n'
  compile(code,'generated','exec');suites[arm]=code
 return suites,dict(expressions=answers,checks=info,digests={a:sha(s) for a,s in suites.items()})
def save(folder,r,compare):
 suites,info=build(r)
 folder.mkdir(exist_ok=True,parents=True)
 for a in ARMS if compare else ['formal']:(folder/('test_'+a+'.py')).write_text(suites[a])
 dump(folder/'trace.json',dict(input=r,decision=info))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('--requirement',required=True,help='UTF-8 text file containing a public requirement')
 p.add_argument('--context',default='',help='public API information')
 p.add_argument('--out',type=Path,required=True)
 p.add_argument('--compare',action='store_true')
 a=p.parse_args()
 r=infer(a.out/'.cache',Path(a.requirement).read_text(),a.context,a.compare)
 save(a.out,r,a.compare)
