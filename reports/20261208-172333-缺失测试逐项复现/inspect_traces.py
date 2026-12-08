"""Inspect diagnostic traces locally on the experiment host. Outputs case summaries."""
import json
from pathlib import Path

def load_json(path):
    return json.loads(path.read_text())

def compact(text, size):
    return ' '.join(text.split())[:size]

run = next(Path('output/runs').iterdir())
for line in Path('cases.tsv').read_text().splitlines():
    instance, sid = line.split()
    stem = f'{instance}_{sid}'
    trace = Path('audit') / (stem + '.trace.jsonl')
    result = run / 'baseline_output/local_codex_gpt-6-luna' / (stem + '.json')
    data = load_json(result) if result.exists() else {}
    if not trace.exists() and not data:
        continue
    calls = []
    messages = []
    for record in trace.read_text().splitlines() if trace.exists() else []:
        event = json.loads(record)
        if event.get('type') != 'item.completed':
            continue
        item = event['item']
        if item['type'] == 'agent_message':
            messages.append(item.get('text', ''))
        if item['type'] == 'mcp_tool_call':
            content = (item.get('result') or {}).get('content') or []
            output = '\n'.join(c.get('text','') for c in content) or str(item.get('error') or '')
            command = (item.get('arguments') or {})
            if isinstance(command, dict):
                command = command.get('command',str(command))
            calls.append((item.get('server'), item.get('tool'), compact(command,100),
                          compact(output[:65],65), compact(output[-320:],320)))
    cert = data.get('certificates',{}).get(sid,{})
    errors=[c for c in calls if c[3] and not c[3].startswith('exit=0') or c[0]!='masked']
    print(json.dumps(dict(instance=instance,sid=sid,delivered=bool(cert.get('code')),
                          setup_error=(data.get('raw_output','')[:220] if data and not cert else ''),
                          tool_calls=len(calls), errors=errors[-4:],
                          last_message=compact(messages[-1],650) if messages else ''),ensure_ascii=False))
