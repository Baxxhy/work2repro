from sgbase import *
def check(k):
 print(k,run(k.rsplit('_',1)[0],{},init+"""
import os
from pathlib import Path
root=Path('/root/my_repo')
out={}
for f in root.glob('build/**/meson-info/*install*.json'):
 out[f.name]=[str(x)[:360] for x in json.loads(f.read_text()).items() if '.so' in str(x)][:1]
print(json.dumps(out))
"""),flush=True)
with cf.ThreadPoolExecutor(4) as pool:list(pool.map(check,json.load(sys.stdin)[:4]))
