"""Post-freeze diagnostic. Discard target bodies in the image without exposing them to synthesis."""
from mask import *
import micro
# Reuse the exact same replacement code. This arm omits the multi-file mask.
worker=micro.worker.replace("sp.run(['git','apply','--whitespace=nowarn','-'],input=d['mask'],text=True,check=True)","").replace("assert '+++ b/'+str(f) in d['mask']","").replace("if matches:","assert len(matches)==1\nif matches:")
def run(job):
 kind,k=job
 patch=get(kind+'候选-12-20.json')[k]
 runner='worker='+repr(Path('trace_inside.py').read_text())+'\n'+Path('solo.py').read_text()
 results=container(dict(patch=patch,runner=runner,pool={k:get('SG_api.json')[k]}),worker)
 print(json.dumps([kind,k,results]),flush=True)
with cf.ThreadPoolExecutor(4) as pool:list(pool.map(run,[(kind,k) for kind in ('原位','修复') for k in tasks]))
