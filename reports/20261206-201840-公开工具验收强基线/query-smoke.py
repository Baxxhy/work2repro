import json,subprocess
from pathlib import Path
args=['/root/.local/bin/codex','exec','--skip-git-repo-check','--ignore-user-config','--ignore-rules','--ephemeral','--model','gpt-6-luna','-s','read-only','-c','model_reasoning_effort="medium"','-c','web_search="disabled"','--json','-']
prompt='Execute exactly this command from the current directory and return the output: python3 probe.py \'[{"ignore":null,"glob":null}]\''
p=subprocess.run(args,input=prompt,text=True,capture_output=True,check=True,timeout=240)
for line in p.stdout.splitlines():
    event=json.loads(line)
    if event.get('type')=='item.completed' and event.get('item',{}).get('type')=='command_execution':
        item=event['item']
        print(json.dumps({k:item.get(k) for k in ('command','exit_code','aggregated_output','status')}))
