from pathlib import Path
from draft import parse,dump,json
import time
rows=json.load(open('.inputs'))
for _ in range(130):
 if all((Path('.work')/k/'draft.json').is_file() for k in rows):break
 time.sleep(3)
d={k:parse(json.load(open(Path('.work')/k/'draft.json'))['answer']) for k in rows}
for pre,sg in [('SG',True),('TE',False)]:
 dump(pre+'_draft.json',{k:v for k,v in d.items() if k.startswith('test_')==sg})
