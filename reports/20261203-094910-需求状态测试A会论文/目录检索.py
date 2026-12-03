import subprocess,concurrent.futures,lxml.html as lh,urllib.parse,re,json
from pathlib import Path
d=next(Path('diagnostics').glob('*094910*'))
us={'ICSE':'https://conf.researchr.org/track/icse-2026/icse-2026-research-track','FSE':'https://conf.researchr.org/track/fse-2026/fse-2026-research-papers','ASE':'https://conf.researchr.org/track/ase-2026/ase-2026-research-track','ISSTA':'https://conf.researchr.org/track/issta-2026/issta-2026-research-papers'}
def go(p):
 k,u=p;b=subprocess.run(['curl','-Ls','-m','25',u],capture_output=True).stdout
 if not b:return k,{}
 r={}
 for a in lh.fromstring(b).xpath('//strong/a[@data-event-modal]'):
  title=' '.join(a.text_content().split());r[u+'#'+a.get('data-event-modal')]=title
 for a in lh.fromstring(b).xpath('//a[@href]'):
  h=urllib.parse.urljoin(u,a.get('href'));t=' '.join(a.text_content().split()).lstrip('- ')
  if '/details/'+k.lower()+'-2026/' in h and '/'+u.split('/')[-1]+'/' in h and len(t)>10:r[h]=max(t,r.get(h,''),key=len)
 return k,r
a=dict(concurrent.futures.ThreadPoolExecutor().map(go,us.items()));(d/'研究轨补查-12-03.json').write_text(json.dumps(a,ensure_ascii=False))
for k,r in a.items():
 print(k,len(r))
 for h,t in r.items():
  if re.search('test|scenario|oracle|workflow|stateful',t,re.I) and not re.search('fuzz|flaky|prioriti|test.time|quantum|vulnerability|compiler|testing of|language model testing',t,re.I):print(t)
