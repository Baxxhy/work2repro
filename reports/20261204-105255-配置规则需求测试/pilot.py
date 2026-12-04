"""Compare two prompts using the same eight-case allowance and finite input space."""
from pathlib import Path
import configparser
import itertools
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
FIELDS = "vsdf"
BASE = """Design executable table-driven acceptance tests of a configuration reader with one named section and one key. An empty slot means that source omits the key. Four slots in order: per-call variables (v), named section (s), DEFAULT section (d), call fallback (f). Present slots supply distinct strings equal to their lowercase letter. Per-call variables take precedence over the section, and section entries override inherited defaults. An inherited default takes precedence over a fallback. With no available value or fallback, lookup raises NoOptionError. Each test is a JSON pair ["binary mask in vsdf order","expected letter or ERROR"]. A one means the slot is present. Give up to eight distinct cases. Return only the JSON array. Do not use any tools."""
ARMS = {"direct": "Generate the tests directly.", "rules": "Before selecting tests, privately enumerate the rules, their interactions and exceptions, then choose tests."}

def run_model(job):
    arm, repeat = job
    prompt = BASE + "\n" + ARMS[arm]
    with tempfile.TemporaryDirectory() as work:
        output = Path(work) / "answer"
        cmd = ["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(output),"-"]
        result = subprocess.run(cmd,input=prompt,text=True,capture_output=True,cwd=work,timeout=1200)
        if result.returncode: raise RuntimeError(result.stderr[-1000:])
        events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        types = [e.get("item",{}).get("type") for e in events if "item" in e]
        if any(t in ("command_execution","web_search","mcp_tool_call") for t in types): raise ValueError(types)
        (HERE/f"{arm}-{repeat}.json").write_text(output.read_text())
        print(arm,repeat,"done",flush=True)

def reference(bits):
    v,s,d,f = map(int,bits)
    c = configparser.ConfigParser(defaults={"k":"d"} if d else {})
    c.add_section("target")
    if s: c.set("target","k","s")
    try: return c.get("target","k",vars={"k":"v"} if v else {},**({"fallback":"f"} if f else {}))
    except configparser.NoOptionError: return "ERROR"

def choose(bits,order):
    return next((x for x in order if bits[FIELDS.index(x)]=="1"),"ERROR")

def score():
    masks = ["".join(x) for x in itertools.product("01",repeat=4)]
    oracle = {m:reference(m) for m in masks}
    assert all(choose(m,FIELDS)==o for m,o in oracle.items())
    # Predeclared fault families: delete any one source; reverse adjacent priorities.
    faults = [FIELDS.replace(x,"") for x in FIELDS]+["svdf","vdsf","vsfd"]
    assert all(any(choose(m,f)!=o for m,o in oracle.items()) for f in faults)
    rows = []
    for flag in ARMS:
        for n in (1,2):
            raw=(HERE/f"{flag}-{n}.json").read_text().strip()
            if raw.startswith("```"): raw="\n".join(raw.splitlines()[1:-1])
            cases=json.loads(raw)
            assert 0<len(cases)<=8 and len({m for m,e in cases})==len(cases)
            valid=all(oracle[m]==e for m,e in cases)
            killed=[f for f in faults if valid and any(choose(m,f)!=e for m,e in cases)]
            rows.append(dict(arm=flag,repeat=n,count=len(cases),valid=valid,killed=killed,missed=[f for f in faults if f not in killed]))
    (HERE/"scores.json").write_text(json.dumps(rows,indent=2))
    print(rows)

if __name__=="__main__":
    if sys.argv[1]=="generate":
        with ThreadPoolExecutor(max_workers=2) as pool: list(pool.map(run_model,[(a,n) for n in (1,2) for a in ARMS]))
    else: score()
