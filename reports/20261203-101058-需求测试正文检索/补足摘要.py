from 采集摘要 import fetch,cache,cf,BeautifulSoup as B,json
def recover(rs):
 ds='|'.join(r[2].split('doi.org/')[1] for r in rs)
 try:
  a=fetch('https://api.openalex.org/works',{'filter':'doi:'+ds,'per_page':100,'select':'doi,abstract_inverted_index'}).json()['results']
  m={x['doi'].lower():x.get('abstract_inverted_index') or {} for x in a}
  for r in rs:
   ix=m.get(r[2].lower(),{});r[3]=' '.join(w for n,w in sorted((n,w) for w,ns in ix.items() for n in ns))
 except Exception as e:print(str(e)[:60],flush=True)
def go(k):
 if k=='IJCAI':
  out=[]
  for a in B((cache/'ijcai').read_bytes() if (cache/'ijcai').exists() else fetch('https://www.ijcai.org/proceedings/2026/').content,'html.parser').select('.paper-row__text'):
   t=a.select_one('.title');doi=a.select_one('a[href*="doi.org"]')
   if t and doi:out.append([k,t.get_text(' ',strip=True),doi['href'],''])
 elif k=='CAV':
  j=fetch('https://api.crossref.org/works',{'filter':'container-title:Computer Aided Verification,from-pub-date:2026-01-01,until-pub-date:2026-12-31','rows':1000,'select':'title,abstract,DOI'}).json()['message'];out=[[k,a['title'][0],'https://doi.org/'+a['DOI'],B(a.get('abstract',''),'html.parser').get_text(' ',strip=True)] for a in j['items'] if '_ ' not in a['DOI'] and '_' in a['DOI']]
 else:out=json.loads((cache/(k+'.json')).read_text())
 miss=[r for r in out if not r[3]]
 with cf.ThreadPoolExecutor(5) as ex:list(ex.map(recover,[miss[i:i+40] for i in range(0,len(miss),40)]))
 (cache/(k+'.json')).write_text(json.dumps(out));print(k,len(out),sum(bool(x[3]) for x in out),flush=True)
with cf.ThreadPoolExecutor(4) as ex:list(ex.map(go,['ICSE','ASE','IJCAI','CAV']))
