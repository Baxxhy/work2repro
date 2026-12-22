"""Legacy 7c2aa64 archive only. Resume a development draft without giving the generators any hidden evaluations."""
from pathlib import Path
import json
import shutil


def load(p):
    return json.loads(p.read_text())

def restore(s,prior):
    # Keep all old paid calls, including unsuccessful requests. Never consult a score.
    for pattern in ("[0-9]*-*","witness*.json","expanded*.json","chosen.json","cost.json"):
        for f in prior.glob(pattern):
            if f.is_dir():shutil.copytree(f,s.dest/f.name)
            else:shutil.copyfile(f,s.dest/f.name)
    s.calls=max([int(f.name.split("-")[0]) for f in prior.glob("[0-9]*-*")]+[0])
    if (prior/"cost.json").exists():s.cost=load(prior/"cost.json")
    plans=sorted(prior.glob("*-requirement/answer.json"))
    if not plans:return
    def plan(role,instructions,data,schema):
        assert role=="requirement"
        return load(plans[-1])
    s.plan=plan
    history=[]
    best=None
    candidates=sorted(prior.glob("*-scenario/answer.json"))
    if candidates:
        last=candidates[-1]
        history=load(last.parent/"request.json")["data"]["history"][-2:]
        history.append(dict(draft=load(last),feedback="Previous budget ended. Submit a complete runnable factory with verified imports."))
    if (prior/"chosen.json").exists():
        cfg=load(prior/"chosen.json")
        i=cfg["step"]
        request=next(f for f in candidates if load(f.parent/"request.json")["data"]["turns_left"]==8-i)
        draft=load(request)
        data=load(prior/("witness%d.json"%i))
        factory=draft["factory"]
        if cfg["expanded"]:
            factory=expand(factory,data["edits"])
            data=load(prior/("expanded%d.json"%i))
        rank=(len(cfg["missing"]),sum("error" in r for r in data["rows"]))
        best=(rank,dict(factory=factory,projection=draft["projection"],api=data["api"]),i,cfg["missing"])
        history.append(dict(draft=draft,feedback=dict(missing=cfg["missing"],rows=data["rows"][:6])))
    s.checkpoint=history,best

def expand(factory,edits):
    # Re-enter the original generator for each edit. Objects mutated during the
    # previous execution and already closed resources must not be reused.
    return factory+"""

_st_original = build_cases
def build_cases():
    yield from _st_original()
    for index, side, key, value in """+repr(edits)+""":
        for j, c in enumerate(_st_original()):
            if j == index:
                fresh = {'args': list(c['args']), 'kwargs': dict(c['kwargs'])}
                fresh[side][key] = value
                yield fresh
                break
"""
