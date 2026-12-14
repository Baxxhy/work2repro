from prepare import *
import re
from collections import Counter
def files(x,sub):
    return list((root/x/sub).glob('*.json'))
def stat():
    counters={}
    for x in ['regen','regen2','regen3','replay','new_replay','infra_retry1','infra_retry2']:
        if not (root/x).exists():continue
        z=(root/(x+'.log')).read_text(errors='replace') if (root/(x+'.log')).is_file() else ''
        if 'regen' in x:
            c=Counter()
            for f in files(x,B):
                b=read(f);c['ok' if b['certificates'] else 'empty']+=1
            progress=str(dict(c))
        else:
            fs=files(x,P)
            progress=f"{len(fs)} outcomes"
        counters[x]=dict(start=z.count('[started '),done=z.count('[done '),errors=z.count('[ERROR]'),git_ok=z.count('ok=True cd /testbed && git add -A'),result=progress,complete=(root/x/'pipeline_stats.json').exists())
    return counters
if __name__=='__main__':
    print(ts(),stat(),flush=True)
    if (root/'finish.log').exists():print((root/'finish.log').read_text()[-320:])
