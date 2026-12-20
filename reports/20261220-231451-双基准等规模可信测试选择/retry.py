from judge import *
def retry(k,r):
 folder=P('.jobs')/k
 if (folder/'evidence.json').exists() or (folder/'extra.json').exists():return
 def parse(s):
  clauses=[];cases=[]
  for l in s.splitlines():
   l=l.strip()
   if l.startswith('Q '):clauses.append(l[2:].strip())
   elif '|' in l:
    x,y,z=l.split('|')
    arr=[[int(m),int(n)] for m,n in re.findall(r'(\d+):([123])',z)]
    if not arr:raise ValueError('line:tier required')
    cases.append([int(x),list(map(int,re.findall(r'\d+',y))),arr])
  if [x[0] for x in cases]!=list(range(1,len(r['ids'])+1)):raise ValueError('candidate number mismatch')
  return dict(clauses=clauses,cases=cases)
 code=r['code']
 inp=dict(requirement=r['text'],numbered_code='\n'.join(f'{j} {v}' for j,v in enumerate(code.splitlines(),1)),candidates=dict(enumerate(r['ids'],1)),atom_types={j:sorted(set(a[0] for a in arr)) for j,arr in atoms(code).items()})
 prompt=EVID+"""\nIMPORTANT formatting override, previous attempt invalid JSON. Instead output plain lines only. First, one line per exact verbatim quoted clause, no quotation marks: Q exact words here
Then one numeric line per candidate, in order, format number|direct clause numbers separated by commas (or empty)|one or more line:tier pairs separated by spaces. Example:
1|1,2|5:1 6:2
2||8:3
No other text or blank lines."""
 v=ask(folder,'extra',prompt,inp,parse)
 dump(folder/'converted.json',v);print('parsed',k,flush=True)
if __name__=='__main__':
 import time
 for _ in range(140):
  todo=[]
  for log,f in [('.telog','.te'),('.sglog','.sgselected')]:
   if not P(log).exists():continue
   for l in P(log).read_text().splitlines():
    if l.startswith('FAIL') and 'evidence' in l:
     k=l.split()[1];folder=P('.jobs')/k
     if not (folder/'extra.json').exists() and not (folder/'extra.retry').exists():todo.append((k,read(f)[k]))
  if todo:
   with cf.ThreadPoolExecutor(3) as pool:
    for p in [pool.submit(retry,*i) for i in todo]:
     try:p.result()
     except Exception as e:print(str(e)[:90],flush=True)
  if P('.end').exists():break
  time.sleep(6)
