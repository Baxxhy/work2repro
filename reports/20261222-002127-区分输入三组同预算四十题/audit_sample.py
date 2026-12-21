"""Scan generative code for this sample's project or task identifiers and compare frozen choices."""
import re
from pathlib import Path
from plan import read
from choose import coverage
data=read('版本与观测-12-22.json')
files=['generate.py','build.py','model.py','plan.py','transport.py','choose.py','signatures.py','sg_headers.py']
projects={x['repo'].split('/')[-1].split('__')[-1] for x in data.values()}
tokens=set(data)|projects
for file in files:
    src=Path(file).read_text()
    hits=[s for s in tokens if re.search(r'(?<![\w])'+re.escape(s)+r'(?![\w])',src,re.I)]
    assert not hits,(file,hits)
summary=read('输入方案-12-22.json')
proof=read('特征与错误假设-12-22.json')
for k,r in summary.items():
    assert r['solver']['valid']==proof[k]['mutations']
    assert all(r['theory'][a]==coverage(r['solver']['valid'],p) for a,p in r['picks'].items())
print(len(files),'generation files;',len(projects),'repository names;',len(data),'task IDs; literal hits 0')
print('checked original hypotheses and coverage on all frozen vectors')
