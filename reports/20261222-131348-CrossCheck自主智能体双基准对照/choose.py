"""Prioritize executable scenes by explicitly supported choices on a finite domain."""
import concurrent.futures as cf,traceback
from plan import Path,read
from model import ask,save

def anchored(text,s):
    q=' '.join(str(s.get('quote') or '').split())
    return q and q in ' '.join(text.split())

def links(text,scenes):
    prior=[]
    for i,a in enumerate(scenes):
        for j,b in enumerate(scenes[:i]):
            if not (a.get('fact') and a.get('fact')==b.get('fact') and all(anchored(text,t) for t in [a,b])):continue
            for u,v in [(i,j),(j,i)]:
                action=scenes[u].get('requires')
                if action is None:continue
                bad=scenes[v].get('excludes') or []
                if action in bad:prior.append([u,v,action,'wrong here'])
                elif u<v and action==scenes[v].get('requires'):prior.append([u,v,action,'same property'])
    return prior

def start(job):
    k,d=job
    data=read('.cache/input.json')[k]
    path=Path('.runs',k,str(d))
    if (path/'plan.json').exists():return
    how=('Plan high-value tests freely, including boundaries. For each scene give input and expected behavior.' if not d else
    '''Propose concrete calls in families. Vary one factor to defeat a plausible shortcut such as ignoring a flag, and try one irrelevant change preserving a property. For comparable observations use the SAME fact name, short canonical STRING answers. Provide scene objects {input, fact, requires: one entailed answer string or null, excludes: list of answers provably wrong here, quote: EXACT contiguous supporting excerpt}. Include other scenes if useful. No converse by silence. A finite checker will find answers correct elsewhere but forbidden here.''')
    try:
        plan=ask(path,1,'Design executable regression tests from the supplied requirement. You can query related repository usage examples by symbol (Base or masked). Return {search:[specific symbols], scenes:[...]}.'+how,data)
    except ValueError:plan={}
    if not isinstance(plan,dict):plan={}
    if d:plan['transfers (source index, receiver index, answer, relation)']=links(data['text'],[s for s in plan.get('scenes',[]) or [] if isinstance(s,dict)])
    save(path/'plan.json',plan)
    print(k,d,flush=True)

def jobs():
    keys=Path('sample.txt').read_text().split()
    return [(k,d) for pair in zip(keys[:20],keys[20:]) for k in pair for d in [0,1]]

def parallel(fun,workers):
    with cf.ThreadPoolExecutor(workers) as pool:
        for f in cf.as_completed([pool.submit(fun,j) for j in jobs()]):
            try:f.result()
            except Exception:traceback.print_exc()
if __name__=='__main__':parallel(start,14)
