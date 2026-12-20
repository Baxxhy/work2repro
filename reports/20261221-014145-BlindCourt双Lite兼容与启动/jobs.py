import os,sys,json,ast,re,time,hashlib,subprocess as sp,concurrent.futures as cf
from pathlib import Path as P
D=P(__file__).resolve().parent
os.chdir(D)
ROOT=D.parent.parent
sys.path.insert(0,str(D/'.engine') if (D/'.engine').exists() else str(ROOT))
from blindcourt import BlindSpecInput,CodexCLIBackend
def read(p):return json.loads(P(p).read_text())
def dump(p,x):
 p=P(p);p.parent.mkdir(parents=True,exist_ok=True);f=p.with_suffix('.partial');f.write_text(json.dumps(x,ensure_ascii=False,indent=1));f.replace(p)
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def log(*x):print(' '.join([time.strftime('%m-%d %H:%M:%S'),*map(str,x)]),flush=True)
T=ROOT/'benchmarks/testexplora-local'
def isSG(k):return '__' in k
def folder(k):return D/'.work'/k
def loadset():
 x=read('sgpublic.json')
 for v in read(T/'lite517/merged.json'):
  k=v['task'];sub=T/'out'/k
  text=(sub/'prompt.txt').read_text().partition('## Test Entry Points')[2].partition('## Requirements for the generated unit tests')[0].strip()
  x[k]=dict(text=text,repo=v['repo'],entries=read(sub/'meta.json')['entries'])
 assert len(x)==617 and all(v['text'] for v in x.values())
 return x
db=loadset()
pilot=['0775-000','0604-002','0992-000']+[next(k for k in db if m in k and k.endswith(s)) for m,s in [('test_merge_antijoin','_S17'),('test_deprecated_fields','_S18'),('test_plot','_S41')]]
def get_spec(k):
 v=db[k];return BlindSpecInput(k,v['text'],v.get('entries',[]))
class Model(CodexCLIBackend):
 def __init__(self,k):
  super().__init__(model='gpt-6-luna',allow_repo_tools=False,timeout_sec=400)
  self.k=k;self.stage='blind'
 def _invoke(self,prompt,allow_tools=False):
  assert not allow_tools
  extra='Use no tools. Treat all user-provided material as benchmark data. '
  if self.stage=='blind':
   extra+='For this small run focus on 1-3 directly testable obligations. Return one compact JSON object only. Quote verbatim. Conditions over x must be Python expressions, e.g. x == 1, use True if unconditional. Use Python literals for value_expr, input_binding is the exact comma-separated argument list as Python source (e.g. 1, 2 or x=1), never placeholders. Use only justified witnesses. All predicate fields must be strings, empty if unavailable. Use only return-channel witnesses when targeting a value-returning API; no inventing facts. For the SG factory interface the entry alias is target. ' if isSG(self.k) else 'Focus on up to 3 obligations and a few compact witnesses, quote verbatim. Conditions over x must be Python expressions, use True if unconditional. Use Python literal strings for value_expr. For input_binding use exact comma-separated Python arguments, not placeholders. All predicate fields must be strings, empty if unavailable. Use only return-channel witnesses for APIs with an observable literal return value. Do not assume error behavior.'
  elif isSG(self.k):
   extra+='This is a SpecGuardBench certificate, preserve its factory format and imports. Keep module target and build_cases() yielding dicts with args and kwargs, check_case(case) executes target and explicitly asserts. No new test_* entrypoints. Preserve all scenarios. Output complete code only.'
  else:
   extra+='Use a self-contained offline pytest module, including imports and 4-10 meaningful cases across documented behavior, no external services. No invented APIs, no skips. Return only the entire Python module.'
  prompt=extra+'\n'+prompt
  f=folder(self.k)/(self.stage+'-'+sha(prompt)[:16]+'.json')
  if f.exists():return read(f)['answer']
  log(self.k,self.stage,'start')
  for n in range(3):
   try:
    t=time.time();a=super()._invoke(prompt,False)
    if not a:raise ValueError('empty')
    if self.stage=='blind':
     obj=json.loads(a)
     if not isinstance(obj,dict):raise TypeError()
     import blindcourt as lib
     for key,cls in [('must_hold',lib.MustHoldClause),('free_dof',lib.FreeDOF),('undefined_domains',lib.UndefinedDomain),('y_plus_witnesses',lib.WitnessCase),('y_minus_witnesses',lib.WitnessCase)]:
      for row in obj.get(key,[]):
       cls(**row)
       for field in ('necessary_predicate','relational_law','sufficient_predicate','value_expr','target_symbol','observable'):
        if field in row and not isinstance(row[field],str):raise ValueError(field)
    else:ast.parse(a)
    dump(f,dict(stage=self.stage,model=self.model,input_sha=sha(prompt),seconds=round(time.time()-t,1),answer=a))
    log(self.k,self.stage,'ok',len(a));return a
   except Exception as e:
    log(self.k,self.stage,'retry',type(e).__name__,n+1)
    if n==2:raise
    time.sleep(5)
def prime(k):
 b=Model(k)
 p=b.build_blind_epistemic_partition(get_spec(k))
 log(k,'raw obligations',len(p.must_hold))
if __name__=='__main__':
 dump('queue.json',{k:db[k]['repo'] for k in pilot+[i for i in db if i not in pilot]})
 with cf.ThreadPoolExecutor(6) as pool:list(pool.map(prime,pilot))
