"""Lightweight static scan for literals naming sampled tasks and repositories."""
import re
from plan import Path,read
def audit(data):
    names={x['repo'].split('/')[-1].split('__')[-1].lower() for x in data.values()}
    hits=[]
    for file in ('choose.py','draft.py','confront.py','tools_local.py','model.py','queue_stage.py'):
        src=Path(file).read_text().lower()
        for term in sorted(set(data)|names):
            if re.search(r'(?<![\w])'+re.escape(term)+r'(?![\w])',src):
                hits.append((file,term))
    print('tasks',len(data),'repos',len(names),'literal matches',hits)
if __name__=='__main__':
    p=Path('版本与机制-12-22.json')
    audit(read(p if p.exists() else '.cache/input.json'))
