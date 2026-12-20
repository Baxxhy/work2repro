"""Run in the archive directory. No model, benchmark, project or generated code execution."""
import hashlib,json,subprocess,sys,os,ast,re
from pathlib import Path
def run(*a):subprocess.run([sys.executable,'-B',*a],check=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['冻结','补验冻结','触发冻结']:
 d=Path(name+'-12-20.txt').read_text().splitlines()
 for line in d[1:]:
  hexf,n=line.split()
  assert digest(Path(n))==hexf,n
 print(name,d[0],len(d)-1,'OK',flush=True)
for file in Path('.').glob('*.py'):compile(file.read_text(),str(file),'exec')
frozen={p:digest(p) for p in Path('.').glob('*.csv')}
for script in [['freeze.py','--replay'],['build_pytest.py'],['build_review.py'],['-c',"exec(open('build_review.py').read().replace('SG_review','SG_active'))"],['score.py'],['verify.py'],['reach.py'],['active_score.py'],['ablate.py'],['hybrid_score.py']]:run(*script)
for p,h in frozen.items():assert digest(p)==h,p
print('csv',len(frozen),'verified')
for p in Path('.').glob('*.md'):
 for url in re.findall(r'\]\(([^)]+)\)',p.read_text()):
  if not url.startswith('https://'):assert Path(url).is_file(),url
b=Path('逐篇文献核验-12-20.md').read_text()
urls=re.findall(r'\]\((https://[^)]+)\)',b)
assert len(set(urls))==len(urls)==83 and b.count('· 正文选读')==13
print('83 distinct literature links and local references OK')
print('standalone pytest modules',len(list(Path('.suites').glob('*/*.py'))))
