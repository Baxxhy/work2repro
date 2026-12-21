"""Only read existing records. Do not call a model, run tests, or alter BlindCourt."""
import csv,json
from pathlib import Path
base=Path(__file__).resolve().parent.parent
lite=base/'20261221-014145-BlindCourt双Lite兼容与启动'
prev=base/'20261221-092516-BlindCourt双Lite效果复核'
with (prev/'逐题效果-12-21.csv').open() as f:
 rows=list(csv.DictReader(f))
loss=[x for x in rows if x['delta']=='-1']
assert len(loss)==4 and len(set(x['repo'] for x in loss))==1
with open('误删案例核对-12-21.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow(['任务','项目','原稿达标','修订达标','已提取零参数异常义务','有未定义域命中','被隔离测试名','匹配条件','验收集隔离函数总数'])
 for x in loss:
  k=x['id']
  p=json.loads((lite/'.work'/k/'review.json').read_text())
  c=p['partition']
  tests=[z for z in p['causal_findings'] if z['kind']=='undefined_raises' and z['test_name'].startswith(('test_no_arg','test_no_arr','test_asserts_when_no_arr'))]
  assert len(tests)==1
  u=next(u for u in c['undefined_domains'] if "'"+u['domain_id']+"'" in tests[0]['detail'])
  yes=any('No arguments are provided' in a['precondition'] and 'AssertionError' in a['observable_effect'] for a in c['must_hold'])
  w.writerow([k,x['repo'],x['before'],x['strict'],int(yes),1,tests[0]['test_name'],u['condition'],x['quarantine']])
print('四条丢失记录与原始审查记录已核对。')
