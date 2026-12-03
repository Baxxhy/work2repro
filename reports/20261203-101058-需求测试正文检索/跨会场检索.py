from 采集摘要 import cf,fetch
import csv
from pathlib import Path
qs=['"requirements-based test generation"','"natural language" AND "acceptance test generation"','"test generation" AND "user stories"','"test generation" AND "business logic"','"acceptance testing" AND "coding agents"','"software requirements" AND "test suite generation"']
qs+=['"test generation" AND "natural language specifications"','"test generation" AND "business rules"','"test writing" AND "coding agents"','"black-box tests" AND "requirement documents"','"test generation" AND "stateful" AND "requirements"','"acceptance criteria" AND "executable tests"']
def go(q):
 try:
  out=[]
  for page in range(1,100):
   data=fetch('https://api.openalex.org/works',{'filter':'from_publication_date:2026-01-01,to_publication_date:2026-12-03','search':q,'page':page,'per_page':100,'select':'title,doi,primary_location,id'}).json()
   out.extend((q,data['meta']['count'],r['title'],r['doi'] or r['id'],((r.get('primary_location') or {}).get('source') or {}).get('display_name','')) for r in data['results'])
   if len(data['results'])<100:break
  return out
 except Exception as e:return [(q,'查询失败','','',str(e)[:100])]
with cf.ThreadPoolExecutor(6) as ex:rows=[r for rs in ex.map(go,qs) for r in rs]
d=Path(__file__).resolve().parent
with (d/'跨会场检索-12-03.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['查询','结果总数','题名','链接','索引来源']);w.writerows(rows)
print(len(rows))
