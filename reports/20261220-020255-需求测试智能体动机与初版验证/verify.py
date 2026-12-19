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
