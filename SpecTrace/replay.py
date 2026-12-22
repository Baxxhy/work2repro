"""Replay fresh Python assertions on one-edit neighbours of a projected observation."""
import re
import json
import traceback
from contextlib import contextmanager

def alternatives(text,prop):
    # Deliberately conservative. Require a literal output disjunction in the quoted clause.
    clause=prop["quote"]
    if not clause or clause.strip()!=text.strip():return ()
    match=re.fullmatch(r"""(?i)\b(?:returns?|outputs?|result (?:is|may be))\s+(?:either\s+)?[`'"]([\w.-]+)[`'"]\s+or\s+[`'"]([\w.-]+)[`'"]\s*[.;]?\s*""",clause)
    if match:return match.groups()
    span=re.fullmatch(r"(?i)(?:returns?|outputs?) (?:any |an? )?integer (?:in|within) \[(-?\d+),\s*(-?\d+)\]\.?",clause)
    if span:
        low,high=map(int,span.groups())
        if low<high:return {"interval":[low,high]}
    return ()

def licensed(old,permission):
    if isinstance(permission,dict):
        lo,hi=permission["interval"]
        if type(old) is int and lo<=old<=hi:
            return [v for v in (old-1,old+1) if lo<=v<=hi]
        return []
    return [v for v in permission if v!=old] if old in permission else []

def neighbourhood(value,desired):
    """One character insert/delete/substitution, Boolean flip or numeric step."""
    if type(value) is bool:yield not value
    elif type(value) in (int,float):
        yield value+1
        yield value-1
    elif type(value) is str:
        for i in range(min(len(value),80)):
            yield value[:i]+value[i+1:]
            yield value[:i]+("X" if value[i]!="X" else "Y")+value[i+1:]
        yield value+"!"
    # A named categorical correction on a violating reference is only a probe.
    # Never call it permitted unless the explicit licence and every guard hold.
    if type(desired) is type(value) and desired!=value and type(value) in (int,float,bool,str):
        yield desired

def run_assert(fn,ctx,obs):
    try:
        fn(ctx,dict(obs))
        return "pass"
    except AssertionError:
        return "reject"
    except Exception as e:
        return "error:"+type(e).__name__

def audit(ctx,obs,judges,laws,permits):
    def verdict(o):
        return {k:(bool(v[0]),v[1],v[2]) for k,v in laws(ctx,dict(o)).items()}
    def decisions(o):
        return [run_assert(j,ctx,o) for j in judges]
    base=verdict(obs)
    before=decisions(obs)
    rows=[]
    def bits(v):return {k:a[0] for k,a in v.items()}
    for pid,(ok,key,desired) in base.items():
        if pid not in permits or key not in obs:continue
        old=obs[key]
        if type(old) not in (str,int,float,bool):continue
        allowed=permits[pid]
        for direction in ("violation","allowed"):
            if direction=="allowed":
                candidates=licensed(old,allowed)
            else:
                candidates=neighbourhood(old,desired)
                if isinstance(allowed,dict) and type(old) is int:
                    lo,hi=allowed["interval"]
                    candidates=sorted([lo-1,hi+1],key=lambda v:abs(v-old))
            for value in candidates:
                if value==old:continue
                new=dict(obs)
                new[key]=value
                try:after=verdict(new)
                except Exception:continue
                if set(after)!=set(base) or any(v[1]!=after[k][1] for k,v in base.items()):continue
                if any(not v[0] or not after[k][0] for k,v in base.items() if k!=pid):continue
                if direction=="allowed":
                    if not (ok and after[pid][0]):continue
                elif after[pid][0]==ok:continue
                actual=decisions(new)
                # Reverse direction for a real violation: require a passing control.
                outcomes=[]
                for a,b in zip(before,actual):
                    if direction=="allowed":
                        outcome={("pass","reject"):"strong",("pass","pass"):"accept"}.get((a,b),"unknown")
                    else:
                        good,bad=(a,b) if ok else (b,a)
                        outcome={("pass","pass"):"weak",("pass","reject"):"kill"}.get((good,bad),"unknown")
                    outcomes.append(outcome)
                rows.append(dict(pid=pid,field=key,direction=direction,original=old,edit=value,
                                 was_valid=ok,actual=actual,outcomes=outcomes))
                break
    return dict(base=bits(base),before=before,edits=rows)

def collect(factory,capture,judges,laws,permits):
    records=[]
    for i,case in enumerate(factory()):
        if i>=40:break
        try:
            with capture(case) as pair:
                ctx,obs=pair
                entry=audit(ctx,obs,judges,laws,permits)
                entry["obs"]=repr(obs)[:1000]
                records.append(entry)
        except Exception as exc:
            records.append(dict(error=type(exc).__name__,trace=traceback.format_exc()[-800:]))
    return records
