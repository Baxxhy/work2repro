import requests,concurrent.futures,re,json
from bs4 import BeautifulSoup as B
from urllib.parse import urljoin,urlsplit,unquote
from pathlib import Path
d=Path(__file__).resolve().parent
urls={
'ICSE':'https://conf.researchr.org/program/icse-2026/program-icse-2026/',
'ISSTA':'https://conf.researchr.org/track/issta-2026/issta-2026-research-papers',
'FSE':'https://conf.researchr.org/program/fse-2026/program-fse-2026/',
'ASE':'https://conf.researchr.org/program/ase-2026/program-ase-2026/',
'ACL':'https://aclanthology.org/2026.acl-long/',
'ICML':'https://icml.cc/virtual/2026/papers.html',
'NeurIPS':'https://neurips.cc/virtual/2026/papers.html',
'ICLR':'https://iclr.cc/virtual/2026/papers.html'}
def get(kv):
 k,u=kv
 try:
  s=B(requests.get(u,timeout=25).content,'html.parser');r={}
  for a in s.select('a[href]'):
   h=urljoin(u,a['href']);t=' '.join(a.stripped_strings).lstrip(' -')
   if len(t)<9:continue
   if '/details/' in h or (k=='ACL' and re.search(r'/2026.acl-long\.\d+/$',h)) or '/poster/' in h:r[h]=max(r.get(h,''),t,key=len)
  return k,r
 except Exception:return k,{}
with concurrent.futures.ThreadPoolExecutor(8) as e:data=dict(e.map(get,urls.items()))
(d/'目录索引-12-03.json').write_text(json.dumps(data,ensure_ascii=False))
for k,r in data.items():
 print(k,len(r))
 for h,t in r.items():
  if re.search(r'(test (?:case|suite|generation|oracle|scenario|input|carving|writing)|unit test|api test|testing (?:of |for )?rest|end.to.end test|stateful test|test generaliz|generali[sz]ing test|validation intention|executab.{0,12}specification|bdd scenario|business logic|api response bod|crud semantics|misguidance effect|incorrect code on test|e2edev|sequence.{0,15} test generation)',t,re.I) and not re.search(r'workshop|doctoral symposium',h,re.I): print(t[:155],'|',urlsplit(h).path.split('/')[3] if '/details/' in h else '')
