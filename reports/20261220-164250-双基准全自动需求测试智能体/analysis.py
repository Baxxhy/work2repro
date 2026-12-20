"""Paired differences and a compact mapping from each reviewer decision to observed outcomes."""
import csv,json,collections
from pathlib import Path as P
def read(stem):return list(csv.DictReader(open(stem+'-12-20.csv')))
def save(stem,rows):
 with open(stem+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
tasks=read('任务对照');examples=read('逻辑核对');matrix=read('逐例执行');bounds=read('可区分性诊断')
count=lambda a: sum(map(int,a))
dst=[]
for bound in bounds:
 k=bound['task'];ds=bound['dataset'];ts={r['arm']:r for r in tasks if r['task']==k}
 t=ts['formal'];es=[r for r in examples if r['task']==k];cases=[r for r in matrix if r['task']==k]
 status=collections.Counter(r['status'] for r in es)
 fmt=lambda r:'预算外' if int(t['extra']) else {'success':'达标','gold_assert':'正确版断言拒绝','gold_error':'正确版异常','miss':'漏检','spill':'非目标误拒'}[r['reason']]
 kind={'positive_error':'正确版观察失败','control_error':'控制版本观察失败','observable':'存在区分信号','exception_only':'仅错误版异常可区分','collision':'观察重合','budget':'预算外'}[bound['category']]
 gold='gold' if ds=='SG' else 'head';bad=k.split('_')[-1] if ds=='SG' else 'base'
 def obs(v):return ' / '.join(x['obs'] for x in cases if x['version']==v)
 dst.append(dict(数据集=ds,任务=k,功能组或仓库=t['group'],范围='原有' if t['old']=='1' else '新增',自审=fmt(ts['self']),简单规则=fmt(ts['rule']),直接采用=fmt(ts['direct']),形式化=fmt(t),固定观察诊断=kind,正确版观察=obs(gold),目标版观察=obs(bad),修订数=status['repaired'],未修订通过数=status['verified'],弃权数=3-status['repaired']-status['verified'],与自审实际差异=count(x['real_vs_self'] for x in es),与规则实际差异=count(x['real_vs_rule'] for x in es)))
save('逐任务诊断',dst)
for ds in ('SG','TE'):
 rows=[r for r in dst if r['数据集']==ds and r['形式化']!='预算外']
 print(ds,'success groups',dict(collections.Counter(x['功能组或仓库'] for x in rows if x['形式化']=='达标')))
 print('changed outcomes',[(r['任务'],r['自审'],r['简单规则'],r['直接采用'],r['形式化']) for r in rows if len(set(r[a] for a in ['自审','简单规则','直接采用','形式化']))>1])
 print('changed real cases',[(r['任务'],r['与自审实际差异'],r['与规则实际差异']) for r in rows if r['与自审实际差异'] or r['与规则实际差异']])
 print('observation diagnosis',dict(collections.Counter(x['固定观察诊断'] for x in rows)))
