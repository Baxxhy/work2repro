"""Input-only stage. There are no benchmark implementations in the model payload."""
import concurrent.futures as cf
import json,sys,time
from pathlib import Path
from model import ask,save

def read(p):
    return json.loads(Path(p).read_text())

def tasks():
    d=read('.cache/input.json')
    keys=Path('sample.txt').read_text().split()
    a,b=([k for k in keys if d[k]['benchmark']==v] for v in ('SG','TE'))
    assert len(a)==len(b)==20 and len(set(keys))==40
    return [k for pair in zip(a,b) for k in pair]

def public(k):
    v=read('.cache/input.json')[k]
    return {name:v[name] for name in ('entries','signatures','text')}

def folder(k):
    p=Path('.runs',k)
    p.mkdir(exist_ok=True)
    return p

def batch(fn,keys,n):
    def invoke(k):
        try:
            print(time.strftime('%T'),k,fn(k),flush=True)
        except Exception as e:
            print(time.strftime('%T'),k,'ERROR',type(e).__name__,str(e)[:340],flush=True)
    with cf.ThreadPoolExecutor(n) as pool:list(pool.map(invoke,keys))

SPEC="""Choose one central, observable and easily confused behavior of a documented entry.
Create a small executable contract for one yes/no event. Give TWO very close alternative
wordings changing the scope, condition, direction or effect (hypothetical foils, never evidence).
Translate the three into independent local rules in the same input vocabulary.
Define 2 to 5 boolean input features, directly constructible from arguments/prestate, never
outputs, correctness or reaching a branch. Include distinctions needed by the foils.
For each clause say where this clause alone REQUIRES the event (yes), where it FORBIDS it
(no). Else unspecified. Preserve one-way implications. Use plain Python boolean expressions
only with feature names p0,p1,..., True,False,and,or,not,parentheses. No comparisons/calls.
domain excludes only logically impossible input combinations. Use concise strings.
Return JSON exactly {"entry":"...","quote":"verbatim supporting excerpt","event":"precise observable proposition",
"features":["meaning of p0","meaning of p1"],"domain":"True","rules":[
{"text":"self-contained faithful paraphrase","yes":"p0 and p1","no":"False"},
{"text":"nearby alternative wording","yes":"p0","no":"False"},
{"text":"another alternative wording","yes":"p1","no":"False"}]}.
First rule is original, other two for contrast only. Do not include rule IDs in text."""

def first(k):
    ask(folder(k),1,SPEC,public(k))
    return 'spec'
if __name__=='__main__':
    batch(first,tasks(),int(sys.argv[1]))
