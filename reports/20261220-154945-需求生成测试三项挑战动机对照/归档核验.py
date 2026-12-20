from pathlib import Path as P
import re,csv,collections,ast
D=P(__file__).resolve().parent
def read(name):
 return list(csv.DictReader((D/(name+'-12-20.csv')).open()))
S=read('逐规格');A=read('逐任务');G=read('逐函数');B=read('精简集外任务');X=read('逐用例干预')
assert len(S)==len({r['id'] for r in S})==291 and sum(bool(a['lite']) for a in S)==100
assert len(A)==517 and len(B)==1872 and len({r['task'] for r in A+B})==2389 and len({r['repo'] for r in A+B})==482
assert sum(int(a['n']) for a in A)==6720 and len(G)==4846
assert len(read('入口复核'))==24 and len(read('同函数数与用例数'))==76 and len(read('真实修复分项目'))==163
assert len([a for a in B if a['pp']])==1813
for k in ('pp','fp','ff','pf'):assert sum(int(z[k]) for z in A)==sum(int(z[k]) for z in G)
print('SpecGuardBench 291 with 100 Lite, TestExplora 2389 across 482 repositories, matched Lite cases 6720')
g=collections.defaultdict(list)
for r in X:
 assert r['base'] in ('pass','fail') and r['head']=='pass' or (r['group']=='原套件' and r['head']=='fail')
 g[r['group']].append(r)
for k,rows in g.items():
 print(k,len(rows),sum(a['head']=='pass' for a in rows),sum(a['base']=='fail' and a['head']=='pass' for a in rows))
 if k in ('原套件','隔离异常函数'):
  assert all(r['match']=='True' for r in rows)
for label,n in [('原套件',103),('隔离异常函数',71)]:
 assert len(g[label])==n and len({a['task'] for a in g[label]})==6
 assert sum(a['base']=='fail' and a['head']=='pass' for a in g[label])==13
assert len(X)==192 and len({r['task'] for r in X})==8
assert all(r['base']=='pass' for r in X if 'False-' in r['case'] and '判据' in r['group'])
assert sum(r['base']=='fail' for r in X if '判据' in r['group'])==4
print('intervention replay passed')
files="""需求生成测试的三项挑战-12-20.md 方法与近邻核验-12-20.md 回放与核验说明-12-20.md 逐例复算.py 配对核查.py 等量对照.py 扩展集.py 双版本回放.py 归档核验.py 逐规格-12-20.csv 入口复核-12-20.csv 逐任务-12-20.csv 逐函数-12-20.csv 精简集外任务-12-20.csv 真实修复分项目-12-20.csv 同函数数与用例数-12-20.csv 逐用例干预-12-20.csv 复算日志-12-20.txt 配对日志-12-20.txt 等量日志-12-20.txt 扩展日志-12-20.txt 双版本日志-12-20.txt""".split()
for fn in files:
 f=D/fn
 s=f.read_text()
 assert s and not re.search(r'(?i)-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-z0-9]{30,}|sk-[a-z0-9_-]{28,}|bearer\s+[a-z0-9_.-]{24,}',s),fn
 if fn.endswith('.py'):ast.parse(s)
 if fn.endswith('.md'):
  for link in re.findall(r'\]\(([^)]+)\)',s):
   if not link.startswith('https://'):assert (D/link).is_file(),link
print('files, relative links, Python syntax and credential patterns checked')
