from maskinfo import *
script=init+"""
from pathlib import Path
sp.run(['git','apply','--whitespace=nowarn','-'],input=d.pop('patch'),text=True,check=True)
t=Path('tests/_core/test_plot.py').read_text().splitlines()
print(json.dumps({str(i):s for i,s in enumerate(t,1) if 1540<=i<=1548 or ('legend' in s and ('assert' in s or 'legend=' in s))}))
"""
for i,p in masks().items():
 if '.test_plot.' in i:print(json.dumps(run(i,dict(patch=p),script),ensure_ascii=False,indent=1))
