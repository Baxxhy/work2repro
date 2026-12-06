import json,shutil,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
tasks=json.loads((root/"blind.json").read_text())
def run(i):
    if (root/f"pred-{i+1:02}.json").exists():
        return
    print("starting", i+1, flush=True)
    prompt=tasks[i]
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        if i>=3:
            for name in ('probe.py',):
                shutil.copy2(root/name,Path(t)/name)
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s",("workspace-write" if i>=3 else "read-only"),"-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        commands=[x['item'] for x in actions if x.get('type')=='item.completed' and x.get('item',{}).get('type')=='command_execution']
        assert i>=3 or not commands
        traces=[]
        for command in commands:
            for line in command.get('aggregated_output','').splitlines():
                try:
                    rows=json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(rows,list) and rows and all(isinstance(y,dict) and set(y)=={'path','ignored'} for y in rows):
                    traces.extend(rows)
        (root/f'probes-{i+1:02}.json').write_text(json.dumps({'commands':len(commands),'queries':traces},indent=2))
        raw=out.read_text(); (root/f"raw-{i+1:02}.txt").write_text(raw); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert isinstance(data["cases"],list)
        (root/f"pred-{i+1:02}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(4) as ex:list(ex.map(run,range(len(tasks))))
