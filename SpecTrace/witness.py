"""Development only. Run the composed certificate and retain evidence for the scenario author."""
import copy
import json
import traceback


def _exercise():
    rows = []
    measurements = []
    original = _observe

    def recording(case):
        x, y = original(case)
        snapshot.append(copy.deepcopy((x, y)))
        return x, y

    # Instrument the boundary, not the assertion. The same check_case runs in the harness.
    check_case.__globals__["_observe"] = recording
    try:
        for i, case in enumerate(build_cases()):
            if i >= 40:
                break
            row = {"i": i}
            rows.append(row)
            snapshot = []
            try:
                check_case(case)
                row["status"] = "pass"
            except (Exception, SystemExit) as exc:
                row["status"] = "reject" if snapshot and isinstance(exc, AssertionError) else "error"
                row["detail"] = traceback.format_exc()[-750:]
                for frame,line in traceback.walk_tb(exc.__traceback__):
                    if frame.f_code is _judge.__code__:
                        row["judge_line"] = line - frame.f_code.co_firstlineno + 1
            if not snapshot:
                continue
            x, y = snapshot[0]
            row.update(x=repr(x)[:600], y=repr(y)[:750])
            measurements.append((row,x,y))
            if _search:
                row["audit"] = _audit(x, y)
    except (Exception, SystemExit):
        rows.append(dict(i=len(rows), status="error", detail=traceback.format_exc()[-750:]))
    finally:
        check_case.__globals__["_observe"] = original
    for row,x,y in measurements:
        try:
            if "peers" in _witness.__code__.co_names:
                # Other independently executed inputs only. Activation still belongs to this case.
                _witness.__globals__["peers"] = copy.deepcopy([u for r,u,_ in measurements if r is not row])
            evidence = _witness(copy.deepcopy(x), copy.deepcopy(y))
            row["witness"] = {k:[bool(a),bool(b),bool(c)] for k,(a,b,c) in evidence.items()}
        except Exception:
            row["witness_error"] = traceback.format_exc()[-450:]
    return rows
