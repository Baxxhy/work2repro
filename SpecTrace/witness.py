"""Finite relational obligations. This module is also executed inside the testbed."""
import inspect
import json
import traceback

RULES = {
    "dedup": "x=input keys sequence; y=None. Need duplicate keys.",
    "override": "x=supplied value, y=default. Need a non-null unequal value and an omitted/default control.",
    "left_join": "x=left keys, y=right keys. Need unmatched and matched left keys.",
    "equality": "x,y=two corresponding vectors of comparable keys. Need all equal and one mismatch per position.",
    "boundary": "x=numeric input, y=threshold. Need below, at and above; use a separate property for each typed boundary.",
    "membership": "x=elements, y=required element. Need presence and absence.",
    "ordering": "x=input sequence of comparable sort keys, y=None. Need inversion and sorted distinct control.",
    "branch": "x=Boolean input selector, y=None. Need both true and false cases.",
    "contrast": "x=input-derived required discriminant, y=same-type competing discriminant of a plausible omission. Need unequal values.",
    "activation": "x=collection of concrete triggering elements from input, y=None. Need a nonempty collection.",
    "unconditional": "only for zero-input behavior. x=number of mandatory stimuli (0), y=None. Reach the callable."
}

def obligations(p):
    rule=p["rule"]
    if rule=="equality":
        return ["same"]+["only-"+str(i) for i in range(p["width"])]
    return {
        "dedup":["duplicate"],"override":["override","default"],
        "left_join":["unmatched","matched"],"boundary":["below","at","above"],
        "membership":["included","excluded"],"ordering":["inverted","ordered"],
        "branch":["true","false"],"contrast":["different"],
        "activation":["present"],"unconditional":["called"]
    }[rule]

def holds(p,fact):
    active,x,y=fact
    if not active:return []
    rule=p["rule"]
    hits=[]
    if rule=="dedup":
        if len(x)>len(set(x)):hits.append("duplicate")
    elif rule=="override":
        hits.append("default" if x is None or x==y else "override")
    elif rule=="left_join":
        if set(x)-set(y):hits.append("unmatched")
        if set(x)&set(y):hits.append("matched")
    elif rule=="equality":
        if len(x)==len(y)==p["width"]:
            diff=[i for i,(a,b) in enumerate(zip(x,y)) if a!=b]
            if not diff:hits.append("same")
            if len(diff)==1:hits.append("only-"+str(diff[0]))
    elif rule=="boundary":
        if x<y:hits.append("below")
        if x==y:hits.append("at")
        if x>y:hits.append("above")
    elif rule=="membership":
        hits.append("included" if y in x else "excluded")
    elif rule=="ordering":
        if len(set(x))>1:hits.append("ordered" if list(x)==sorted(x) else "inverted")
    elif rule=="branch":
        if isinstance(x,bool):hits.append(str(x).lower())
    elif rule=="contrast":
        if type(x) is type(y) and x!=y:hits.append("different")
    elif rule=="activation":
        if x is not None and len(x)>0:hits.append("present")
    elif rule=="unconditional" and x==0:hits.append("called")
    return hits

def goals(props):
    return [p["id"]+"/"+h for p in props for h in obligations(p)]

def measure(props,fn,factory,project):
    rows=[]
    solutions={}
    for i,case in enumerate(factory()):
        if i>=40:break
        row={"i":i,"hits":[]}
        rows.append(row)
        try:
            assert set(case)=={"args","kwargs"}
            args,kw=case["args"],case["kwargs"]
            assert type(args) in (tuple,list) and isinstance(kw,dict)
            try:sig=inspect.signature(fn)
            except (ValueError,TypeError):sig=None
            if sig:sig.bind(*args,**kw)
            facts=project(case)
            row["facts"]=repr(facts)[:750]
            hits=[]
            for p in props:
                key=p["id"]
                if key in facts:
                    hits.extend(key+"/"+s for s in holds(p,facts[key]))
            for prop in props:
                if prop["id"] in facts:
                    for g,side,k,u in solve(prop,facts[prop["id"]],case,project,goals(props)):
                        solutions.setdefault(g,[i,side,k,u])
            try:
                value=fn(*args,**kw)
                row["returned"]=type(value).__name__
            except Exception as exc:
                row["raised"]=type(exc).__name__+": "+str(exc)[:240]
                if sig is None and isinstance(exc,TypeError):continue
            row["hits"]=hits
        except Exception:
            row["error"]=traceback.format_exc()[-600:]
    missing=sorted(set(goals(props)).difference(h for r in rows for h in r["hits"]))
    return dict(rows=rows,missing=missing,edits=[solutions[g] for g in missing if g in solutions])

def solve(p,fact,case,project,missing):
    """Enumerate the adjacent cells of a threshold/Boolean partition. Re-read every proposal."""
    import math
    active,x,y=fact
    if not active:return []
    if p["rule"]=="boundary" and type(x) in (int,float) and type(y) in (int,float):
        if type(x) is int:
            domain=[math.ceil(y)-1,int(y),math.floor(y)+1]
        else:
            domain=[float(y)-0.25,float(y),float(y)+0.25]
    elif p["rule"]=="branch" and type(x) is bool:
        domain=[not x]
    else:return []
    out=[]
    for side,values in (("kwargs",case["kwargs"].items()),("args",enumerate(case["args"]))):
        for k,v in values:
            if type(v) is not type(x) or v!=x:continue
            for u in domain:
                if u==x:continue
                c={"args":list(case["args"]),"kwargs":dict(case["kwargs"])}
                c[side][k]=u
                try:
                    updated=project(c)[p["id"]]
                    if updated[1]!=u:continue
                    for h in holds(p,updated):
                        goal=p["id"]+"/"+h
                        if goal in missing:out.append((goal,side,k,u))
                except Exception:continue
    return out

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
