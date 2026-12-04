"""Extract upstream terminal-state checks independently of Luna outputs."""
import ast,hashlib,json,sys
from pathlib import Path
from airflow_study import predicates,study
path=Path(sys.argv[1])
assert hashlib.sha256(path.read_bytes()).hexdigest()=="8e36922f98d60db9007de97027f62d001e493775e17d9bb81a00fed91b524921"
rows=[]
for fn in ast.walk(ast.parse(path.read_text())):
    if not isinstance(fn,ast.FunctionDef):continue
    calls=[x for x in ast.walk(fn) if isinstance(x,ast.Call) and isinstance(x.func,ast.Name)]
    make=next((c for c in calls if c.func.id=="get_task_instance"),None)
    check=next((c for c in calls if c.func.id=="_test_trigger_rule"),None)
    if not make or not make.args or not check:continue
    pol=getattr(make.args[0],"attr","")
    if pol not in study.spec:continue
    kw={k.arg:k.value for k in make.keywords}
    if not all(isinstance(kw.get(k),ast.Constant) for k in ("success","failed","skipped","upstream_failed","removed","done")):continue
    states=[k for k in ("success","failed","skipped","upstream_failed") for i in range(kw[k].value)]
    if kw["removed"].value or kw["done"].value!=len(states) or not states:continue
    expect=not any(k.arg=="expected_reason" for k in check.keywords)
    if fn.name=="test_none_failed_min_one_success_tr_skipped":
        assert "SKIPPED" in ast.unparse(fn.decorator_list[0])
        expect=False  # Scheduler marks downstream skipped when all upstream skipped.
    assert predicates(states)[pol]==expect,(fn.name,states)
    rows.append(dict(test=fn.name,rule=pol,states=states,eligible=expect))
Path("upstream-checks.json").write_text(json.dumps(rows,indent=2))
print(len(rows),[r['test'] for r in rows])
