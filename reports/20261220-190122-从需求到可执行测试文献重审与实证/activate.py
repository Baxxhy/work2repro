from audit import *
from trigger import gate
import agent,datetime,hashlib
GUIDE="""Check whether the draft can exercise the actual subject AND each stated precondition of the obligation. Public name hints mined from other unlabelled drafts may be wrong. If a default is required, include a scenario where the system actually makes the default decision. A syntactic candidate is not evidence of reachability. Keep existing working behavior and change only what is needed."""
def produce(pair):
 k,a=pair;r=rows[k];src=seeds[k]['solo_cross'];t=gate(r,seeds)
 hints={key:t[key] for key in ('phrase','possible_symbol','default_option','other_drafts')}
 if a=='activation':hints=t
 data=dict(target=r['text'],context=r['context'],draft=src,notes=hints)
 return ask(Path('.work')/k,a,COMMON8+'\n'+REVIEW+'\n'+GUIDE,data,parse)
def one(pair):
 try:produce(pair);print('ok',*pair,flush=True)
 except Exception as e:print('FAILED',*pair,str(e)[:90],flush=True)
if __name__=='__main__':
 rows={r['key']:r for r in map(json.loads,open('.inputs'))}
 seeds=json.load(open('SG_probes.json'));review=json.load(open('SG_review.json'))
 selected={k for k in rows if gate(rows[k],seeds)}
 jobs=[(k,a) for k in sorted(selected) for a in ['symbol','activation']]
 random.Random(122026).shuffle(jobs)
 if 'freeze' not in sys.argv:
  with cf.ThreadPoolExecutor(6) as w:list(w.map(one,jobs))
 else:
  def deny(*a,**kw):raise RuntimeError()
  agent.sp.run=deny
  data={};logs={}
  for k in rows:
   data[k]={};logs[k]={}
   for a in ['symbol','activation']:
    data[k][a]=produce((k,a)) if k in selected else review[k]['self']
    if k in selected:
     item=json.load(open(Path('.work')/k/(a+'.json')))
     logs[k][a]=[item['key'],item['history']]
  dump('SG_active.json',data);dump('触发推理-12-20.json',logs)
  with open('触发冻结-12-20.txt','x') as f:
   print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),file=f)
   for n in '触发试验设计-12-20.md trigger.py activate.py 触发检查-12-20.json SG_active.json 触发推理-12-20.json'.split():print(hashlib.sha256(Path(n).read_bytes()).hexdigest(),n,file=f)
