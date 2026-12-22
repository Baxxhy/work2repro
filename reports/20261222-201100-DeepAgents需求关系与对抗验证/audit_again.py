"""Optional local rerun within the disposable test workspace."""
import json,subprocess,os,sys
def play(select=''):
    r=subprocess.run([sys.executable,'/tmp/relations.py','original'],capture_output=True,env=dict(os.environ,SELECT=select,FORMAT=FORMAT))
    try:return json.loads(r.stdout.split(b'EVIDENCE=')[-1].splitlines()[0])
    except Exception:return dict(reason=r.stderr.decode(errors='replace')[-800:])
base=play()
print('original',base)
for row in base.get('calls',[]):
    if not row['item']:continue
    for side in ('bad','good'):
        if side not in row:continue
        trial=play(str(row['at'])+side)
        injected=next((r for r in trial.get('calls',[]) if r.get('injected')==side and r['item']==row['item'] and r['input']==row['input'] and r[side]==row[side]),None)
        print(row['item'],row['at'],side,row[side],trial.get('status',{}).get(row['item']) if injected else 'unknown')
