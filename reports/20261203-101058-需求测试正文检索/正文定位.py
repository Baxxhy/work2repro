import json,csv,hashlib,re
from pathlib import Path
d=Path(__file__).resolve().parent;p=Path('/tmp/seabstracts');files={}
for k,t,u,n,h,m in json.loads(next(d.glob('正文覆盖*')).read_text()):
 if n:files[t]=(k,u,p/'fulltexts'/u.rstrip('/').split('/')[-1])
for k,t,u,s,n,h in list(csv.reader(open(next(d.glob('候选正文覆盖*')),encoding='utf-8-sig')))[1:]:
 if int(n):files[t]=(k,u,p/'candidate-text'/hashlib.sha256(t.encode()).hexdigest()[:16])
with (d/'正文命中页-12-03.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['会场','题名','链接','同时涉及规格及测试的 PDF 页码','相关段落需人工复核'])
 for t,(k,u,src) in sorted(files.items()):
  s=src.read_text().split('\f');hits=[]
  for i,page in enumerate(s,1):
   page=re.sub(r'\s+',' ',page)
   if re.search('business (?:logic|rule)|user stor|requirements?|specifications?|workflow',page,re.I) and re.search(r'acceptance (?:tests?|criteria)|test (?:cases?|suites?|scripts?|oracles?|generation)|black.box test|metamorphic test',page,re.I):hits.append(str(i))
  w.writerow([k,t,u,','.join(hits),'包含附录；同页命中可能源于相关工作或参考文献'])
print(len(files))
