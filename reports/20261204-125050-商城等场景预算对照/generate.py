import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
base="""Design exactly three concrete black-box acceptance scenarios for this shopping-cart requirement. The harness puts one item into a cart and attempts to redeem a $10 coupon. The customer qualifies if the eligible items total is at least the coupon minimum. No taxes or shipping fees. Choose the data and expected final cart total for each scenario. Use an item price in whole dollars divisible by five and at least $20, and a positive whole-dollar minimum. Return JSON with a cases array of exactly three objects with integer fields price, minimum, total. Use no tools."""
conditions={"single":"No other promotion applies, so the eligible items total equals the item's price.", "stack":"An automatic 20% product discount applies first. The eligible items total for the coupon must use the reduced price."}
def run(job):
    cond,i=job
    prompt=base+" "+conditions[cond]
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert len(data["cases"])==3 and all(type(c[k]) is int for c in data["cases"] for k in ("price","minimum","total"))
        (root/f"{cond}-{i}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(3) as ex:list(ex.map(run,[(c,i) for i in range(1,4) for c in conditions]))
