from pathlib import Path
import io,json,tarfile,sys
root=Path.cwd()
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as t:
 for run in (Path('.'),Path('repeat'),Path('isolated')):
  for cell in ('delete_generate','delete_fixture','usage_generate','usage_fixture'):
   p=run/cell
   if not (p/'task.json').exists():continue
   for name in ('task.json','answer1.json','prompt.txt','score1.json','run1.log'):
    f=p/name
    if f.exists():t.add(f,arcname=str(f))
   f=p/'events1.jsonl'
   if f.exists():
    events=[json.loads(l) for l in f.read_text().splitlines() if l.startswith('{') and l.endswith('}')]
    rec={'completed':any(e['type']=='turn.completed' for e in events),'commands':sum(e['type']=='item.completed' and e.get('item',{}).get('type')=='command_execution' for e in events)}
    b=json.dumps(rec).encode(); i=tarfile.TarInfo(str(p/'generation.json'));i.size=len(b);t.addfile(i,io.BytesIO(b))
  for f in (run/'replays').glob('*/*/result.json'):
   t.add(f);t.add(f.parent/'runverified.log')
