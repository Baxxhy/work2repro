"""Direct requirement-to-test generation. Memory-only SQLite, declarative probes."""
from pathlib import Path
import concurrent.futures, json, tempfile, subprocess, sqlite3, sys
from collections import Counter
P=Path(__file__).resolve().parent
spec={
"FAIL":"On a uniqueness violation, FAIL ends the current SQL statement with a constraint error. Earlier row changes made by that statement survive. The surrounding transaction stays active.",
"ABORT":"On a uniqueness violation, ABORT ends the current SQL statement with a constraint error and undoes all changes made by that statement. Successful earlier statements in the transaction survive and the transaction stays active.",
"IGNORE":"On a uniqueness violation, IGNORE skips the offending row and proceeds with later rows of the statement. The uniqueness violation raises no error; valid rows take effect."}
common="""Create an executable acceptance test suite for SQLite based on the stated requirement. Return only JSON, an array of up to six independently initialized test cases. Each case is an array of step objects with fields sql (one SQLite statement), and optional error (boolean, default false) and rows (expected result matrix; omit to skip result comparison). Use only a fresh in-memory database, standard BEGIN/COMMIT/ROLLBACK, CREATE TABLE, INSERT and SELECT. For the operation under test explicitly name the specified OR policy in an INSERT. The runner executes each step in order including after expected errors. No tools. Do not depend on SQLite error wording. Output may cover any useful cases."""
def generate(job):
    policy,n=job
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"answer"
        cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        ret=subprocess.run(cmd,input=common+"\n"+spec[policy],cwd=tmp,text=True,capture_output=True,timeout=1500)
        if ret.returncode: raise RuntimeError(ret.stderr[-800:])
        ev=[json.loads(l) for l in ret.stdout.splitlines() if l.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in ev)
        (P/f"{policy}-{n}.json").write_text(out.read_text())
        print(policy,n,flush=True)
def execute(case,policy,version):
    db=sqlite3.connect(":memory:",isolation_level=None)
    import re
    try:
        for idx,step in enumerate(case):
            sql=step["sql"].strip()
            if not re.match(r"^(BEGIN|COMMIT|END|ROLLBACK|CREATE\s+TABLE|INSERT|SELECT)\b",sql,re.I): return [idx,"unsupported"]
            if re.search(r"\b(load_extension|readfile|writefile|attach|pragma)\b",sql,re.I): return [idx,"unsupported"]
            sql=re.sub(r"\bINSERT\s+OR\s+"+policy+r"\b","INSERT OR "+version,sql,flags=re.I)
            try: rows=[list(r) for r in db.execute(sql).fetchall()]
            except sqlite3.Error as e:
                if step.get("error"): continue
                return [idx,type(e).__name__,str(e)]
            if step.get("error"):return [idx,"missing error"]
            if "rows" in step and rows!=step["rows"]: return [idx,"rows",rows,step["rows"]]
        return []
    finally: db.close()
def evaluate():
    out=[]
    for pol in spec:
        for n in (1,2):
            raw=(P/f"{pol}-{n}.json").read_text().strip()
            if raw.startswith("```"):raw="\n".join(raw.splitlines()[1:-1])
            cases=json.loads(raw); assert 1<=len(cases)<=6
            format_ok=all(isinstance(case,list) for case in cases)
            if not format_ok:
                assert all(isinstance(step,dict) and "sql" in step for step in cases)
                cases=[cases]  # Diagnostic only: unwrapped single case.
            out.append(dict(policy=pol,repeat=n,format_ok=format_ok,cases=[{v:execute(c,pol,v) for v in ("ABORT","FAIL","IGNORE","ROLLBACK")} for c in cases]))
    (P/"scored.json").write_text(json.dumps({"sqlite":sqlite3.sqlite_version,"results":out},indent=2))
    for r in out:
        valid=[c for c in r["cases"] if not c[r["policy"]]]
        print(r["policy"],r["repeat"],len(valid),len(r["cases"]),[v for v in ("ABORT","FAIL","IGNORE","ROLLBACK") if any(c[v] for c in valid)])
if __name__=="__main__":
    if sys.argv[1]=="run":
        with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(generate,[(p,n) for n in (1,2) for p in spec]))
    else:evaluate()
