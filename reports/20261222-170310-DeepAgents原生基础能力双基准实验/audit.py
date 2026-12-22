from pathlib import Path
import csv,collections,json,hashlib
def rows(n):return list(csv.DictReader(open(n+'.csv',encoding='utf-8-sig')))
def load(p):return json.loads(p.read_text())
ks=Path('sample.txt').read_text().split()
a=rows('trajectory_summary')
notes=Path('case_notes.txt').read_text().splitlines()
f=[r for r in rows('results') if r['arm']=='final']
assert len(f)==len(a)==len(notes)==len(set(ks))==40
title=dict(A='环境、协议或跳过',B='对象、调用与状态',C='规则理解',D='场景或路径遗漏',E='断言与参考结果冲突',F='自主执行中断',U='触发原因未定')
lines=['# 逐题失败复核','北京时间 2026-12-22。40 题、33 个项目，未严格达标 33/40（82.5%）。按首先能确定的主要障碍归一类。次因和不确定性见各行。断言冲突不一定证明需求解释有错。','', '|主因|SG /20|TE /20|合计 /33|','|---|---:|---:|---:|']
for k,v in title.items():
 ns=[sum(t.startswith(k+'|') for t in part) for part in [notes[:20],notes[20:]]]
 lines.append(f'|{k} {v}|{ns[0]}|{ns[1]}|{sum(ns)} ({sum(ns)/33:.1%})|')
print(*lines[5:],sep='\n')
lines+=['','序号从 sample.txt 第 1 行开始。以实际落盘的测试命令计数。对照服务器 .runs/complete/任务号 下的 final.py、events.jsonl、exec 与 .scores/complete/任务号.json 的 results.final。已完成生成和冻结后才用于离线解释。','', '|序号及项目|主因|实跑命令数|有检出|依据及次因|','|---|---|---:|---|---|']
ps=set()
for i,(k,n,t,r) in enumerate(zip(ks,notes,a,f)):
 assert k==t['task']==r['task'] and int(r['strict'])==int(n=='OK')
 for phase in ['formal','recovered','complete']:
  p=Path('.runs',phase,k)
  for path in p.glob('calls/*/result.json'):
   if not (path.parent/'reuse').exists():ps.add(path.resolve())
 if n=='OK':continue
 code,body=n.split('|')
 lines.append(f"|{i+1} {t['repo']} {k.split('_')[-1]}|{code}|{t['runs']}|{r['hit']}|{body}|")
Path('failure_analysis.md').write_text('\n'.join(lines)+'\n')
stats=collections.Counter()
for path in ps:
 s=load(path);stats.update({k:v or 0 for k,v in s['usage'].items()})
 assert json.loads((path.parent/'rpc.log').read_text().splitlines()[0])=={'model':'gpt-6-luna','reasoningEffort':'medium'}
print(len(ps),stats)
for b in ['SG','TE']:
 subset=[x for x in a if x['bench']==b]
 print(b,[(key,sum(int(t[key])>0 for t in subset)) for key in ['source_py','test_py','runs','after_error','task_calls']])
 print(b,[(x['repo'],x['task'][-5:]) for x in f if x['bench']==b and int(x['strict'])])
 print(b,sum(int(x['siblings']) for x in f if x['bench']==b and int(x['clean'])))
print('transport errors',len({p.resolve() for p in Path('.runs').glob('*/*/calls/*/transport.json') if p.parts[1] in ['formal','recovered','complete']}))
