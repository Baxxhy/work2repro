from plan import tasks,folder,read
from pathlib import Path
for label in ['SG','TE']:
    keys=[k for k in tasks() if ('__' in k)==(label=='SG')]
    print(label,len(keys),'tasks')
    for name in ('1.json','match.json','draft.py','4.json','5.json','audit.json','delivery.json'):
        print(name,sum((folder(k)/name).exists() for k in keys),end=' | ')
    print('scored',sum(Path('.scores',k+'.json').exists() for k in keys))
    r=[read(folder(k)/'audit.json') for k in keys if (folder(k)/'audit.json').exists()]
    print('trios',sum(len(x['before']) for x in r),'edited',sum(x['edited'] for x in r),
          'issues',sum(bool(x['error']) for x in r))
for f in Path('.cache').glob('*.finished'):print(f,f.read_text()[:200])
