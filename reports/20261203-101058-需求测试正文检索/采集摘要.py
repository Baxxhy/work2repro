import concurrent.futures as cf,json,re,requests,time
from pathlib import Path
from lxml import etree
from bs4 import BeautifulSoup
cache=Path('/tmp/seabstracts');cache.mkdir(exist_ok=True)
def fetch(u,params=None):
 for i in range(3):
  try:
   r=requests.get(u,params=params,timeout=45);r.raise_for_status();return r
  except requests.RequestException:
   if i==2:raise
   time.sleep(1+i)
def cr(k):
 pref={'ICSE':'3744916.','ASE':'3832783.'}
 if k in pref:
  q={'query.container-title':{'ICSE':'Proceedings of the 2026 IEEE/ACM 48th International Conference on Software Engineering','ASE':'Proceedings of the 41st IEEE/ACM International Conference on Automated Software Engineering'}[k]}
  u='https://api.crossref.org/works'
 else:
  j={'PAC':'2994-970X','PACMPL':'2475-1421','AAAI':'2374-3468'}[k];u=f'https://api.crossref.org/journals/{j}/works';q={}
 q.update({'filter':'from-pub-date:2026-01-01,until-pub-date:2026-12-31','rows':400,'select':'DOI,title,abstract,issue,container-title','cursor':'*'})
 if k in pref:
  q['filter']='container-title:'+q.pop('query.container-title')
 out=[]
 for it in range(23):
  j=fetch(u,q).json()['message'];rs=j['items'];count=0
  for a in rs:
   if k in pref and not a['DOI'].startswith('10.1145/'+pref[k]):continue
   g=a.get('issue',k) if k in ['PAC','PACMPL'] else k
   if k=='PACMPL' and not re.search('PLDI|OOPSLA|POPL',g,re.I):continue
   out.append((g,a['title'][0],'https://doi.org/'+a['DOI'],BeautifulSoup(a.get('abstract',''),'html.parser').get_text(' ',strip=True)));count+=1
  if not rs or len(rs)<q['rows']:break
  q['cursor']=j['next-cursor']
  (cache/(k+'.json')).write_text(json.dumps(out))
 return out
def work(k):
 try:
  if k=='ACL':
   f=cache/'acl';root=etree.fromstring(f.read_bytes() if f.exists() else fetch('https://raw.githubusercontent.com/acl-org/acl-anthology/master/data/xml/2026.acl.xml').content)
   def txt(a,tag):return ''.join(a.find(tag).itertext()) if a.find(tag) is not None else ''
   out=[(k,txt(a,'title'),'https://aclanthology.org/'+'2026.acl-long.'+a.get('id')+'/',txt(a,'abstract')) for a in root.xpath('volume[@id="long"]/paper')]
  elif k in ['ICML','NeurIPS','ICLR']:
   site={'ICML':'icml.cc','NeurIPS':'neurips.cc','ICLR':'iclr.cc'}[k];base='https://'+site
   html=fetch(base+'/virtual/2026/papers.html').text
   paths=re.findall(r'"([^"]+\.json)"',html); print(k,paths,flush=True)
   for idx,path in enumerate(paths):
    a=fetch(base+path).json();(cache/(k+str(idx)+'raw')).write_text(json.dumps(a))
   return
  else:out=cr(k)
  (cache/(k+'.json')).write_text(json.dumps(out));print(k,len(out),sum(bool(x[3]) for x in out),flush=True)
 except Exception as e:print(k,str(e)[:300],flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(10) as ex:list(ex.map(work,['ACL','PAC','ICSE','ASE','PACMPL','AAAI','ICML','ICLR','NeurIPS']))
