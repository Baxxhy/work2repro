from pathlib import Path
import ast,csv,hashlib,sys,re,subprocess
root=Path(__file__).resolve().parent
assert root==Path.cwd()
def files():return [p for p in root.iterdir() if p.is_file() and not p.name.startswith('.') and not p.name.endswith('.tmp')]
for p in files():
 txt=p.read_text()
 if p.suffix=='.py':ast.parse(txt)
 if p.suffix=='.md':
  for ref in re.findall(r'\]\(([^)]+)\)',txt):
   if not ref.startswith('https://'):assert Path(ref).exists(),ref
 assert not re.search(r'(?i)(?:sk-[a-z0-9_-]{22,}|gh[pousr]_[a-z0-9]{20,}|Bearer [A-Za-z0-9._-]{12,}|BEGIN [A-Z ]*PRIVATE KEY|https?://\S+:\S+@)',txt),p
before={p:p.read_bytes() for p in files() if p.suffix=='.csv' or p.name.startswith('suite_')}
for script in ['汇总.py','feedback.py','pair.py','compile_suite.py']:
 subprocess.run([sys.executable,'-B',script],check=True)
for p,v in before.items():assert p.read_bytes()==v,p
for f in root.glob('suite_*.py'):assert f.read_text().count('def test_')==10
subprocess.run(['bash','-n','queue.sh'],check=True)
print('输入计数、聚合复算、反例类型、模板编译、相对链接、常见凭据模式和队列脚本语法检查完成。')
def data(name):
 return list(csv.DictReader(open(name+'-12-20.csv')))
post=sum((data(n) for n in ['事后路径对照','事后运算符对照','事后预期来源']),[])
cases=data('模板真实回放')
for group,n,fail in [(cases,30,6),(post,16,6)]:
 for state in ('gold','mutant'):
  records=[r for r in group if r['version']==state]
  assert sum(int(r['n']) for r in records)==n
  assert sum(int(r['error']) for r in records)==0
  assert sum(int(r['fail']) for r in records)==(0 if state=='gold' else fail)
for arm in ['initial','review','formal']:
 assert [r['id'] for r in cases if r['arm']==arm and int(r['fail'])]==['S17']
print('模板与事后回放计数已核对。')
if Path('三组官方评测-12-20.csv').exists():
 rows=data('三组官方评测')
 assert len(rows)==12
 for arm in ['direct','formal','review']:
  g=[r for r in rows if r['arm']==arm]
  assert {r['id'] for r in g}=={'S5','S17','S19','S22'}
  assert all(int(r['control_count'])>0 for r in g)
  print(arm,{kind:sum(r['status']==kind for r in g) for kind in ['sound','fp','miss','control','broken']},sum(int(r['control_count']) for r in g),'controls')
