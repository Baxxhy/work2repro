from generate import *
import agent,datetime,hashlib
ARMS=['solo','context','solo_cross','cross']
def module(src,mode):
 pairs=[(i,j) for i in range(4) for j in range(4) if mode=='matrix' or i==j or (mode=='same' and i//2==j//2)]
 body=src+'\nimport copy as _copy\n\ndef test_requirement():\n    values = [observe(j) for j in range(4)]\n'
 for i,j in sorted(pairs,key=lambda u:u[0]!=u[1]):
  body+=f'    assert bool(accept({i}, _copy.deepcopy(values[{j}]))) is {i//2==j//2}\n'
 compile(body,'delivered','exec');return body
def seal():
 data={};logs={}
 def deny(*a,**kw):raise RuntimeError('unexpected inference')
 agent.sp.run=deny
 for row in map(json.loads,open('.inputs')):
  k=row['key'];data[k]={};logs[k]={}
  for a in ARMS:
   path=Path('.work')/k/(a+'.json')
   if not path.exists():print('missing',k,a);continue
   r=json.loads(path.read_text())
   assert r['model']==agent.MODEL
   if a=='solo_cross':
    s=ask(path.parent,a,COMMON8+'\n'+CROSS,dict(target=row['text'],context=row['context']),parse)
   else:s=generate(row,a,path.parent)
   logs[k][a]=[r['key'],r['history']]
   data[k][a]=s
 assert len(data)==28
 dump('SG_probes.json',data);dump('推理记录-12-20.json',logs)
 return data
def export(data):
 for k,v in data.items():
  assert re.fullmatch('[A-Za-z_0-9]+',k)
  d=Path('.suites')/k;d.mkdir(exist_ok=True,parents=True)
  for a,s in v.items():
   parse(s)
   for mode in (['diag','same','matrix'] if a.endswith('cross') else ['diag']):
    (d/('test_'+a+'_'+mode+'.py')).write_text(module(s,mode))
if __name__=='__main__':
 if '--replay' in sys.argv:export(json.load(open('SG_probes.json')))
 else:
  assert not Path('冻结-12-20.txt').exists()
  data=seal();export(data)
  names='预先核验方案-12-20.md 样本-12-20.csv prepare.py generate.py solo_cross.py agent.py freeze.py inside.py sg_runner.py SG_probes.json 推理记录-12-20.json'.split()
  with open('冻结-12-20.txt','w') as f:
   print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),file=f)
   for n in names:print(hashlib.sha256(Path(n).read_bytes()).hexdigest(),n,file=f)
  print('modules',sum(map(len,data.values())))
