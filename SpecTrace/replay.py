"""Blindly generated semantic contrasts, instantiated on real observations in the testbed."""
_hits = []


def _decision(fn, x, y):
    _hits.clear()
    try:
        fn(*copy.deepcopy((x,y)))
        return "pass" if _hits else "skip"
    except AssertionError:
        return "reject" if _hits else "error:AssertionError"
    except Exception as e:
        return "error:"+type(e).__name__


def _same(a,b):
    return type(a) is type(b) and a == b


def _local(a,b):
    # A scalar leaf, or one insertion/deletion within a sequence. No object swaps.
    scalars = (bool, int, float, str, type(None))
    if type(a) in scalars and type(b) in scalars:
        return not _same(a,b)
    if type(a) in (tuple,list) and type(b) is type(a) and abs(len(a)-len(b)) == 1:
        small, big = sorted([a,b], key=len)
        return any(type(big[i]) in scalars and _same(big[:i]+big[i+1:],small) for i in range(len(big)))
    return False


def _patch(obj, path, change):
    key = path[0]
    val = _patch(obj[key], path[1:], change) if len(path)>1 else change
    if isinstance(obj, tuple):
        items = list(obj)
        items[key] = val
        return tuple(items)
    result = copy.copy(obj)
    result[key] = val
    return result


def _audit(x,y):
    checks = [_draft] + ([_candidate] if _revising else [])
    out = dict(actual=[_decision(fn,x,y) for fn in checks], pairs=[], ignored=0)
    try:
        for i, proposal in enumerate(_pairs(*copy.deepcopy((x,y)))):
            if i>=60:
                break
            k, path, good, other = proposal
            k = str(k)
            if isinstance(path,str):
                path = [path]
            if k not in _directions or not path or not _local(good,other):
                out["ignored"] += 1
                continue
            old = y
            for key in path:
                old = old[key]
            if not (_same(old,good) or _same(old,other)):
                out["ignored"] += 1
                continue
            a,b = _patch(y,path,good),_patch(y,path,other)
            results = [[_decision(fn,x,a),_decision(fn,x,b)] for fn in checks]
            out["pairs"].append(dict(id=k,path=path,good=repr(good)[:240],other=repr(other)[:240],
                                     original_good=_same(old,good),results=results))
    except Exception as e:
        out["problem"] = type(e).__name__
    return out
