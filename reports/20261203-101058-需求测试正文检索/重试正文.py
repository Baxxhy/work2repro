from pathlib import Path
import csv,requests,subprocess,hashlib,concurrent.futures as cf
d=Path(__file__).resolve().parent;p=Path('/tmp/seabstracts');path=next(d.glob('候选正文覆盖*.csv'))
with path.open(encoding='utf-8-sig') as f:head,*rs=csv.reader(f)
def recover(r):
 if int(r[4]):return
 k,t,u,*_=r;urls=[]
 try:
  if 'doi.org' in u:
   doi=u.split('doi.org/')[1]
   if doi.startswith('10.1145/'):urls.append('https://dl.acm.org/doi/pdf/'+doi+'?download=true')
   j=requests.get('https://api.semanticscholar.org/graph/v1/paper/DOI:'+doi,params={'fields':'openAccessPdf,externalIds'},timeout=7).json()
   if (a:=j.get('externalIds',{}).get('ArXiv')):urls.insert(0,'https://arxiv.org/pdf/'+a)
   if (purl:=(j.get('openAccessPdf') or {}).get('url')):urls.append(purl)
  else:
   j=requests.get('https://api.openalex.org/works',params={'filter':'title.search:'+t.split(':')[0][:90],'per_page':5,'select':'title,locations'},timeout=9).json()
   for a in j.get('results',[]):
    if a['title'].casefold()==t.casefold():urls += [x['pdf_url'] for x in a['locations'] if x.get('pdf_url')]
 except Exception:pass
 for src in list(dict.fromkeys(urls))[:3]:
  try:
   v=requests.get(src,timeout=10)
   if not v.content.startswith(b'%PDF'):continue
   doc=subprocess.run(['pdftotext','-layout','-','-'],input=v.content,capture_output=True,timeout=20).stdout.decode(errors='replace')
   if len(doc)<2500:continue
   (p/'candidate-text'/hashlib.sha256(t.encode()).hexdigest()[:16]).write_text(doc);r[3:]=[src,len(doc),hashlib.sha256(doc.encode()).hexdigest()];break
  except Exception:continue
with cf.ThreadPoolExecutor(12) as ex:list(ex.map(recover,rs))
with path.open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(head);w.writerows(rs)
print(len(rs),sum(int(r[4])>0 for r in rs))
