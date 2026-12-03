from pathlib import Path
import json,csv,gzip,re,collections,glob
p=Path('/tmp/seabstracts');d=Path(__file__).resolve().parent
def cut(a,pat):return bool(re.search(pat,a,re.I|re.S))
rows={}
for f in p.glob('*.json'):
 for k,t,u,a in json.loads(f.read_text()):rows[u]=(k,t,u,a)
for k,host in [('ICML','icml.cc'),('NeurIPS','neurips.cc'),('ICLR','iclr.cc')]:
 a=json.loads((p/(k+'1raw')).read_text())
 if (p/(k+'0raw')).exists():titles=[(str(r['id']),r['name'],'https://'+host+r['virtualsite_url']) for r in json.loads((p/(k+'0raw')).read_text())['results'] if r.get('virtualsite_url')]
 else:
  index=json.load(open(glob.glob('diagnostics/20261203-094910*/目录索引*.json')[0]))[k];titles=[(u.split('/')[-1],t,u) for u,t in index.items()]
 for id,t,u in titles:rows[u]=k,t,u,a.get(id,'')
pat1=r'generat(?:e[ds]?|ing|ion of)\s+(?:[\w-]+\s+){0,6}(?:test cases?|unit tests?|test suites?|test scripts?|test oracles?|acceptance tests?)|test (?:case |suite |oracle )?(?:generation|synthesis)|unit tests?|test suites?|functional tests?|test scripts?|test cases?|test writing|test-driven development|acceptance tests?|metamorphic test|black.box test|executable (?:tests?|properties)|user acceptance testing'
pat2=r'natural.language|specification|requirements?|business (?:logic|rules?)|workflow|preconditions?|user.intent|programming (?:problem|instruction)|problem (?:description|statement)|user stor|temporal dependenc|state transitions?'
stats=collections.defaultdict(lambda:[0,0,0])
with gzip.open(d/'题录与筛查状态-12-03.csv.gz','wt',encoding='utf-8',newline='') as f,open(d/'摘要命中候选-12-03.csv','w',encoding='utf-8-sig',newline='') as g:
 w=csv.writer(f,lineterminator='\n');z=csv.writer(g,lineterminator='\n')
 w.writerow(['来源','题名','链接','有摘要','双主题命中']);z.writerow(['来源','题名','链接'])
 seen=set()
 for k,t,u,a in rows.values():
  key=(k,re.sub(r'\W+','',t.lower()))
  if key in seen:continue
  seen.add(key)
  ok=cut(a,pat1) and cut(a,pat2);s=stats[k];s[0]+=1;s[1]+=bool(a);s[2]+=ok;w.writerow([k,t,u,int(bool(a)),int(ok)])
  if ok:z.writerow([k,t,u])
print(dict(stats));print('all',list(map(sum,zip(*stats.values()))))
(d/'摘要覆盖-12-03.json').write_text(json.dumps(stats,indent=2))
