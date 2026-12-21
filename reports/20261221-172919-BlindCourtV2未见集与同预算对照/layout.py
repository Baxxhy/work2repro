from sgbase import *
def check(k):
 print(k,run(k.rsplit('_',1)[0],{},init+"""
import os
from pathlib import Path
roots=[Path('/root/my_repo'),Path('/testbed'),Path(sys.prefix)/'lib'/('python'+str(sys.version_info.major)+'.'+str(sys.version_info.minor))/'site-packages']
out={}
for root in roots:
 if not root.exists():continue
 files=[str(x.relative_to(root)) for x in root.rglob('*.so')]
 out[str(root)]=[len(files),files[:3],[x for x in files if any(n in x for n in ['pandas_parser','_check_build','_c_internal_utils','_erfa'])][:6], [f.name for f in root.glob('*editable*')]]
print(json.dumps(out))
"""),flush=True)
with cf.ThreadPoolExecutor(4) as pool:list(pool.map(check,json.load(sys.stdin)[:4]))
