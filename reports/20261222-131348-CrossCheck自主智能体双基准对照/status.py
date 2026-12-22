from pathlib import Path
import json,datetime
r=Path('.runs')
print(datetime.datetime.now(),[len(list(r.rglob(str(i)+'.json'))) for i in range(1,7)],'done',len(list(r.rglob('final.json'))),'scored',len(list(Path('.scores').glob('*.json'))))
for p in ['stage1.log','draft.log','end.log','score.log','.cache/sg.log']:
    if Path(p).exists():
        s=Path(p).read_text()
        print(p,len(s.splitlines()),s.count('Traceback'),s[-90:])
