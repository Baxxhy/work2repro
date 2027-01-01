from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys,os,time,hashlib,json,datetime
R=Path(__file__).resolve().parent
os.chdir(R)
os.environ.update(PYTHONDONTWRITEBYTECODE='1',DOCKER_HOST='unix:///run/mutate-docker.sock',TZ='Asia/Shanghai')
time.tzset()
def now():return datetime.datetime.now().astimezone().isoformat()
def load(p,default=None):return json.loads(p.read_text()) if p.exists() else default
def slot(s):return R/'slots'/s
def run(phase,keys):
 def job(s):
  with (slot(s)/(phase+'.log')).open('w') as f:
   print(now(),phase,s,flush=True)
   ret=subprocess.run([sys.executable,'-u','slot.py',phase,s],stdout=f,stderr=subprocess.STDOUT)
   print(now(),phase,s,ret.returncode,flush=True)
 with ThreadPoolExecutor(3) as pool:list(pool.map(job,keys))
keys=(R/'slots.txt').read_text().splitlines()
assert len(set(keys))==12 and not (R/'frozen.json').exists()
start=now()
run('online',keys[2:5]+keys[:2]+keys[5:])
frozen={s:{a:hashlib.sha256((slot(s)/(a+'.py')).read_bytes()).hexdigest() for a in 'ABC' if (slot(s)/(a+'.py')).exists()} for s in keys}
(R/'frozen.json').write_text(json.dumps(frozen,indent=2))
meta=load(R/'offline.json')
assert all(frozen[s]['A']==meta[s]['sha'] for s in keys)
run('score',[s for s in keys if len(frozen[s])>1])
from collections import Counter
scores={s:dict(A=meta[s],**load(slot(s)/'scores.json',{})) for s in keys}
def cause(m):
 if not m:return '未完成，见日志'
 return '、'.join(k for k,v in [('缺交',m['missing']),('损坏',m['broken']),('漏检',not m['detect']),('原版误拒',m['gold']),('对照误拒',m['cross'])] if v) or ('正确' if m['faith'] else '无效')
def cost(s,a):
 logs=[load(slot(s)/f'{a}{i}.json',{}).get('cost',{}) for i in (1,2,3)]
 return sum(l['input']-l['cached']+l['output'] for l in logs if l),sum(bool(l) for l in logs)
def rate(x):
 x=list(x)
 return f'{sum(x)}/{len(x)} ({sum(x)/len(x):.1%})' if x else '—'
def counts(s,prefix=''):
 t=[v for k,v in load(slot(s)/'trials.json',{}).items() if k.startswith(prefix)]
 return [len(t),sum(v['valid'] for v in t),sum(v['fixed'] for v in t)]
def fmt(values):return '/'.join(map(str,values))
lines=['# 反事实行为证据试验',f'北京时间 {start} 至 {now()}','',f'12 个固定开发槽位，各项目数量 {dict(Counter(v["project"] for v in meta.values()))}。','',
'|案例|项目|A|B|C|违规候选/有效/修复|合法候选/有效/修复|B/C 新增净 Token|','|---|---|---|---|---|---|---|---|']
for s,m in scores.items():
 lines.append('|'+ '|'.join([meta[s]['case'],meta[s]['project'],*(cause(m.get(a)) for a in 'ABC'),fmt(counts(s,'v')),fmt(counts(s,'l')),fmt(cost(s,a)[0] for a in 'BC')])+'|')
lines+=['','|组|官方结果|Faithfulness|Detection|False Alarm|Recovery|Regression|新增净 Token|含初稿净 Token|已记录调用|','|---|---|---|---|---|---|---|---|---|---|']
for a in 'ABC':
 pairs=[(m['A'],m[a]) for m in scores.values() if a in m]
 vals=[rate(y['faith'] for x,y in pairs),rate(y['detect'] for x,y in pairs),rate(y['gold'] or y['cross'] for x,y in pairs),rate(y['faith'] for x,y in pairs if not x['faith']),rate(not y['faith'] for x,y in pairs if x['faith'])]
 extra,n=map(sum,zip(*(cost(s,a) for s in keys)))
 lines.append(f'|{a}|{len(pairs)}/12|'+ '|'.join(vals)+f'|{extra}|{extra+sum(v["net"] for v in meta.values())}|{n}|')
for p,label in [('v','违规'),('l','合法')]:
 lines+=['',label+'候选/有效/回放修复为 '+fmt(map(sum,zip(*(counts(s,p) for s in keys))))]
lines+=['','## 逐例说明','仅统计已返回评分的配对。成本覆盖所有已记录调用，调用中断时为下界。分层小样本不能估计全量效果。']
for s,m in scores.items():
 lines+=['',f'### {meta[s]["case"]}（{s}）']
 for a in 'BC':
  reason=load(slot(s)/(a+'3.json'),{}).get('reply',{}).get('reason','无修订记录')
  lines+=['',f'{a} 评分为{cause(m.get(a))}。模型修订理由为 {reason}']
 for k,v in load(slot(s)/'trials.json',{}).items():
  lines+=['',f'{k} 执行结果 {v.get("outcome","未执行")}，有效 {v["valid"]}，回放修复 {v["fixed"]}。'+load(slot(s)/'C2.json',{}).get('reply',{}).get(k,'未核验')]
 for name in ['B.error','C.error','online.log','score.log']:
  path=slot(s)/name
  if path.exists() and (name.endswith('.error') or 'Traceback' in path.read_text()):lines+=['',f'异常记录见 slots/{s}/{name}']
(R/'实验结果-01-01.md').write_text('\n'.join(lines))
print(now(),'done',flush=True)
