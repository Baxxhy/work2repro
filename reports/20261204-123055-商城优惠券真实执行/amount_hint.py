import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
prompt="""Create one concrete black-box acceptance test for this user story: As a customer I want a coupon's items total rule to be evaluated against the price already reduced by other promotions. The test harness puts one item into the cart, applies an automatic 20 percent product discount and then attempts to redeem a $10 coupon with a minimum eligible items total. There is no tax or shipping fee. Choose a positive item price (whole dollars divisible by five and at least $20) and a positive coupon minimum (whole dollars), and specify expected cart total and total discount amount after the coupon attempt. Return only JSON with integer dollar fields price, minimum, total, discount (positive discount amount). Use no tools."""
prompt+=" Choose values that distinguish using the original price from using the already-reduced price for eligibility, and verify your expected outcome against the stated rule."
def run(i):
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert all(type(data[k]) is int for k in ["price","minimum","total","discount"])
        (root/f"hint-{i}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(3) as ex:list(ex.map(run,range(1,7)))
