"""Generation only. No model code runs on the host. Audits use the same functions as check_case."""
import json
import re
import traceback


def _licensed(p, old, expected):
    """Whitelist positive freedoms, scoped to a quoted output clause and a fixed input."""
    q, op = p["quote"], p["op"]
    if not p["licensed"] or not _satisfies(op, old, expected):
        return []
    if op == "unordered" and re.search(r"(?i)in any order|order (?:does not matter|is irrelevant)|order-independent", q):
        if type(old) in (list, tuple):
            for i in range(len(old)-1):
                if old[i] != old[i+1]:
                    return [old[:i] + old[i:i+2][::-1] + old[i+2:]]
    if op == "one_of" and type(expected) in (tuple, list):
        match = re.search(r"""(?i)\b(?:returns?|outputs?|result (?:is|may be))\s+(?:either\s+)?[`'"]([\w.-]+)[`'"]\s+or\s+[`'"]([\w.-]+)[`'"](?=\s*[.;]?\s*$)""", q)
        if match and set(expected) == set(match.groups()):
            return [v for v in expected if v != old]
    if op == "range" and type(old) is int:
        m = re.search(r"(?i)\b(?:returns?|outputs?) (?:any |an? )?integer (?:in|within) \[(-?\d+),\s*(-?\d+)\]\.?\s*$", q)
        if m and list(map(int, m.groups())) == list(expected):
            return [v for v in (old-1, old+1) if expected[0] <= v <= expected[1]]
    if op == "matches" and type(old) is str and re.search(r"(?i)case[- ]insensitive|ignoring case", q):
        return [old[:i] + c.swapcase() + old[i+1:] for i, c in enumerate(old) if c.isalpha()][:1]
    return []


def _proposals(p, x, old, e, ok):
    """Edit one semantic component. Never substitute a different call's output."""
    op = p["op"]
    if not ok:
        if op == "equal":
            yield "restore-required", e
        elif op == "one_of":
            for v in e:
                yield "restore-choice", v
        elif op == "range":
            yield "restore-bound", min(e, key=lambda v: abs(v-old))
        elif op == "contains" and isinstance(old, str) and isinstance(e, str):
            yield "restore-required-token", old+e
        elif op == "excludes" and isinstance(old, str) and isinstance(e, str):
            yield "remove-forbidden-token", old.replace(e, "")
        return
    try:
        if p["rival"] != "None":
            yield "rival", _rival[p["id"]](x)
    except Exception:
        pass
    if op == "range":
        for n in sorted([e[0]-1, e[1]+1], key=lambda v: abs(v-old)):
            yield "cross-bound", n
    if op == "contains" and type(old) is str and type(e) is str:
        yield "drop-required-token", old.replace(e, "")
    if op == "excludes" and type(old) is str and type(e) is str:
        yield "introduce-forbidden-token", old+e
    if isinstance(old, bool):
        yield "invert-truth", not old
        yield "missing-boolean", None
    elif old is None:
        if p["field"] == "error":
            yield "unexpected-exception", "ValueError"
    elif type(old) is str:
        if p["field"] == "error":
            yield "missing-exception", None
        # Remove one *whole* semantic token of the required value.
        for token in sorted(set(re.findall(r"\w+|[^\w\s]+", old)), key=lambda t:(len(t), t))[:20]:
            yield "omit-token", old.replace(token, "", 1)
        yield "missing-field", None
    elif type(old) in (tuple, list):
        for i in range(min(len(old), 10)):
            yield "omit-item", old[:i]+old[i+1:]
            yield "duplicate-item", old[:i+1]+old[i:]
    elif type(old) in (float, int) and op == "equal":
        yield "boundary-of-equality", e+1 if e >= 0 else e-1


def _admissible(reason, old, new):
    scalar = (str, bool, float, int, type(None))
    if type(old) in scalar and type(new) in scalar:
        if type(old) is type(new) and old == new:
            return False
        if type(old) != type(new) and old is not None and new is not None:
            return False
        return True
    return reason in ("omit-item", "duplicate-item", "permission") and type(old) in (list, tuple) and type(new) is type(old)


def _distance(a, b):
    if type(a) is str and type(b) is str:
        i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]:
            i += 1
        j = 0
        while j < min(len(a), len(b))-i and a[-1-j] == b[-1-j]:
            j += 1
        return max(len(a), len(b))-i-j
    if a is None or b is None:
        return 1000
    return 1


def _decision(fn, x, y, e):
    try:
        return "pass" if fn(x, y, e) is True else "skip"
    except AssertionError:
        return "reject"
    except Exception as exc:
        return "error:"+type(exc).__name__


def _outcome(direction, ok, a, b):
    if direction == "allowed":
        if a == "pass" and b == "reject":
            return "strong"
        return "accept" if a == b == "pass" else "unknown"
    good, bad = (a, b) if ok else (b, a)
    if good in ("pass", "skip") and bad in ("pass", "skip"):
        return "unexecuted" if "skip" in (good, bad) else "weak"
    return "kill" if good == "pass" and bad == "reject" else "unknown"


def _distinguishes(p, x):
    k = p["id"]
    if not _focus[k](x):
        return False
    if p["rival"] == "None":
        return True
    # A contrast that itself satisfies the claim cannot expose the shortcut.
    return not _satisfies(p["op"], _rival[k](x), _expect[k](x))


def _audit_case(x, y, trace):
    states, active = {}, {}
    for p in _PROPS:
        k, f = p["id"], p["field"]
        row = states[k] = {}
        try:
            row["pre"] = bool(_pre[k](x))
            if not row["pre"]:
                continue
            try:
                row["focus"] = _distinguishes(p, x)
            except Exception:
                row["focus"] = False
            row["activated"] = _active(p, trace)
            row["observed"] = f in y
            if not row["observed"]:
                continue
            e = _expect[k](x)
            row["truth"] = _satisfies(p["op"], y[f], e)
            row["before"] = _decision(_draft[k], x, y[f], e)
            row["canonical"] = _decision(_canonical[k], x, y[f], e)
            active[k] = (p, e)
        except Exception as exc:
            row["error"] = type(exc).__name__
    for k, (p, e) in active.items():
        row = states[k]
        if not row["activated"] or not p["grounded"]:
            continue
        if any("error" in r or (r.get("pre") and "truth" not in r) for r in states.values()):
            continue
        if any(not states[h]["truth"] for h in active if h != k):
            continue
        f, ok = p["field"], row["truth"]
        old = y[f]
        row["edits"] = []
        for direction in ("violation", "allowed"):
            try:
                options = (list(_proposals(p, x, old, e, ok)) if direction == "violation"
                           else [("permission", b) for b in _licensed(p, old, e)])
            except Exception:
                continue
            legal = [(r, b) for r, b in options if _admissible(r, old, b)]
            if direction == "violation" and any(r == "rival" for r, b in legal):
                # The input-derived rival has priority over generic field edits.
                legal.sort(key=lambda z: (z[0] != "rival", _distance(old, z[1])))
            else:
                legal.sort(key=lambda z: _distance(old, z[1]))
            for reason, b in legal:
                try:
                    new = dict(y)
                    new[f] = b
                    verdict = {h:_satisfies(q["op"], new[q["field"]], expected)
                               for h,(q,expected) in active.items()}
                    if any(not v for h,v in verdict.items() if h != k):
                        continue
                    if direction == "allowed" and not (ok and verdict[k]):
                        continue
                    if direction == "violation" and verdict[k] == ok:
                        continue
                except Exception:
                    continue
                result = _decision(_draft[k], x, b, e)
                repaired = _decision(_canonical[k], x, b, e)
                tag = _outcome(direction, ok, row["before"], result)
                after = _outcome(direction, ok, row["canonical"], repaired)
                row["edits"].append(dict(direction=direction, field=f, reason=reason,
                                         old=repr(old)[:240], new=repr(b)[:240], original_valid=ok,
                                         draft=result, candidate=repaired, tag=tag, after=after))
                break
    return states


def _collect(audit):
    rows = []
    for i, case in enumerate(build_cases()):
        if i >= 40:
            break
        entry = dict(i=i)
        rows.append(entry)
        try:
            x, y, trace = _capture(case, _PROPS)
            entry.update(inputs=repr(x)[:700], observations=repr(y)[:700], trace=trace)
            if audit:
                entry["props"] = _audit_case(x, y, trace)
            else:
                for p in _PROPS:
                    k = p["id"]
                    r = entry.setdefault("props", {}).setdefault(k, {})
                    try:
                        r["pre"] = bool(_pre[k](x))
                        r["focus"] = r["pre"] and _distinguishes(p, x)
                        r["activated"] = r["pre"] and _active(p, trace)
                        r["observed"] = p["field"] in y
                        if r["pre"]:
                            _expect[k](x)
                    except Exception as exc:
                        r["error"] = type(exc).__name__+": "+str(exc)[:100]
        except Exception:
            entry["error"] = traceback.format_exc()[-550:]
    return rows
