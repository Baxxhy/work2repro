import json,re,csv,glob,concurrent.futures,requests
from pathlib import Path
d=Path(__file__).resolve().parent
old=list(csv.DictReader(open(glob.glob('diagnostics/20261130-135051*/*主表*')[0],encoding='utf-8-sig')))
def norm(t):return re.sub(r'[^a-z0-9]','',t.lower())
rows={}
def add(k,track,t,u,cat):
 t=re.sub(r"Distinguished Paper(?: Award)?$", "", t).strip()
 key=norm(re.sub(r" *\(Experience Paper\)$","",t,flags=re.I))
 if key not in rows:rows[key]=[k,track,t,u,cat]
cats=[
('需求、规格或意图驱动','Uncovering Business Logic|Generating Project-Specific|Sakura:|WebTestPilot|From Natural Language to Executable Properties|Compiling Large Multi.modal Requirement|CASCADE: Detecting|Generalizing Test Cases|Doc2Test:|Requirements-Augmented Generation|Requirements Coverage-Guided|From Runnable Code|Testora:|Feature-Focused Test Generation|DSpec2Test:|End-to-End Regulatory Compliance|E2EDev:|Expecto:'),
('状态、顺序、项目上下文与可执行性','SAINT:|MioHint:|Speculate: Generating REST|AutoHIL:|E-Test: E|Every Scenario Matters:|ConUT:|SAINT:|CRUDinfer:|LLM Test Generation via Iterative|Industrial Practice of LLM.based Test Case Carving|Knowledge Matters: Injecting|Context Matters: Improving|RESTifAI:|Enabling Black-box RPC|RustGTC:|Piece by Piece: Automating|FuncDroid:|DragonCrawl:|TestAgent: A Multi-Agent LLM Framework for Repository|Retrieval-Augmented Test Generation: How Far|Automated Knowledge-Aware Test Reuse|TestTailor:|Automated Software Test Generation at Industry Scale|LLM-Assisted Input-Requirement-Aware Differential Testing|From Greedy Steps to Global Optimization|Parallelization in System-level Testing'),
('测试判据、漏检及质量评测','RESTOR: Automated|RBCTest:|Measuring the Influence of Incorrect Code|Evaluating and Mitigating the Misguidance|Do Coverage and Mutation Scores|PBT-Bench:|TestExplora:|Defects4REST:|Escaping the Self-Repair Trap|Documentation vs. Code Patterns|PropCov:|Test vs Mutant:|LLMutantKiller:|Towards More Realistic Assertion Generation|TORI: A Tool|Clotho: Measuring')]
def category(t):return next((c for c,pat in cats if re.search(pat,t,re.I)),None)
pac=json.loads(next(d.glob('PACMSE*')).read_text())
for r in pac:
 t=r['title'][0];c=category(t)
 if c:add(r['issue'],'Research / '+r['issue']+(' Experience' if 'Experience Paper' in t else ''),t,'https://doi.org/'+r['DOI'],c)
for r in old:
 t=r['英文题名'];k=r['会议、期刊或状态']; c=category(t)
 if r['年份']=='2026' and c and re.match('ISSTA|FSE|ASE |ICSE|ACL 主会',k):add(k.split()[0],k,t,r['来源'],c)
for k,tr,t,u in json.loads(next(d.glob('会场题录-*')).read_text()):
 c=category(t)
 if c and not re.search('journal.first|workshop|student|doctoral|keynote|tutorial',tr,re.I):add(k,tr,t,u,c)
idx=json.loads(next(d.glob('目录索引*')).read_text())
for k in ['ICML','NeurIPS']:
 for u,t in idx[k].items():
  if category(t):add(k,'会议论文',t,u,category(t))
t='Expecto: Extracting Formal Specifications from Natural Language Description for Trustworthy Oracles';add('PLDI','Research',t,'https://pldi26.sigplan.org/details/pldi-2026-papers/89/Expecto-Extracting-Formal-Specifications-from-Natural-Language-Description-for-Trust',category(t))
def find(r):
 if '/track/' not in r[3]:return
 try:
  j=requests.get('https://api.crossref.org/works',params={'query.bibliographic':r[2],'rows':3,'select':'title,DOI'},timeout=12).json()
  for a in j['message']['items']:
   if norm(a['title'][0])==norm(r[2]):r[3]='https://doi.org/'+a['DOI'];break
 except Exception:pass
with concurrent.futures.ThreadPoolExecutor(16) as e:list(e.map(find,rows.values()))
out=sorted(rows.values(),key=lambda r:(r[4],r[0],r[2]))
with (d/'论文清单-12-03.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['会议','轨道','完整题名','出版或会场入口','研究关系']);w.writerows(out)
print(len(out))
for r in out: print(r[0],r[1],r[2][:48])
