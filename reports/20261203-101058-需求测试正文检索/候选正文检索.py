import csv,json,glob,re,subprocess,requests,concurrent.futures as cf,hashlib
from pathlib import Path
from bs4 import BeautifulSoup
p=Path('/tmp/seabstracts');d=Path(__file__).resolve().parent;ft=p/'candidate-text';ft.mkdir(exist_ok=True)
rs=list(csv.reader(open(next(d.glob('摘要命中*.csv')),encoding='utf-8-sig')))[1:];ai={}
for k in ['ICML','ICLR','NeurIPS']:
 for r in json.loads((p/(k+'0raw')).read_text())['results']:
  if r.get('paper_url') and 'openreview.net/forum?id=' in r['paper_url']:ai[r['name']]=r['paper_url'].replace('forum?id=','pdf?id=')
def read(r):
 k,t,u=r;doc=None;sources=[];key=hashlib.sha256(t.encode()).hexdigest()[:16]
 if u.startswith('https://aclanthology.org/'):
  local=p/'fulltexts'/u.rstrip('/').split('/')[-1]
  if local.exists():doc=local.read_text();sources=[u.rstrip('/')+'.pdf']
  else:sources=[u.rstrip('/')+'.pdf']
 if t in ai:sources.append(ai[t])
 if 'doi.org' in u:
  try:
   j=requests.get('https://api.openalex.org/works/'+u,timeout=10).json();loc=j.get('locations') or []
   sources.extend(x['pdf_url'] for x in loc if x.get('pdf_url') and 'arxiv.org' in x['pdf_url'])
   sources.extend(x['pdf_url'] for x in loc if x.get('pdf_url') and x['pdf_url'] not in sources)
  except Exception:pass
 for src in sources[:3]:
  try:
   if not doc:
    v=requests.get(src,timeout=14);v.raise_for_status()
    if not v.content.startswith(b'%PDF'):continue
    doc=subprocess.run(['pdftotext','-layout','-','-'],input=v.content,capture_output=True,timeout=20).stdout.decode(errors='replace')
   if len(doc)<2500:doc=None;continue
   (ft/key).write_text(doc)
   return [k,t,u,src,len(doc),hashlib.sha256(doc.encode()).hexdigest()]
  except Exception:continue
 return [k,t,u,'',0,'']
with cf.ThreadPoolExecutor(16) as ex:res=list(ex.map(read,rs))
with (d/'候选正文覆盖-12-03.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['会场','题名','地址','正文来源','正文字符数','文本SHA256']);w.writerows(res)
print('candidate pdf',sum(bool(x[4]) for x in res),len(res))
