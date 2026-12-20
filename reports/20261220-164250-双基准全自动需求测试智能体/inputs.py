from pathlib import Path as P
import json,csv,hashlib
D=P(__file__).resolve().parent
oldsg=set('test_deprecated_fields_S6 test_deprecated_fields_S9 test_deprecated_fields_S15 test_deprecated_fields_S18 test_deprecated_fields_S20 test_deprecated_fields_S21 test_pipeline_S12 test_pipeline_S38'.split())
oldte=[17,95,254,472,499,1232,1233,1397]
teids=oldte+[2,31,56,80,111,119,163,275,280,339,420,474,491,553,627,666,689,898,946,1231]
base=D.parent.parent/'benchmarks/testexplora-local'
rows=[]
for i in teids:
 k=f'{i:04}-000';d=base/'out'/k
 p=(d/'prompt.txt').read_text()
 api,doc=p.split('## Documentation',1)
 doc=doc.split('## Requirements for the generated unit tests')[0].strip()
 api=api.split('## Test Entry Points',1)[1]
 imports=p.split('```python')[-1].split('<generated')[0]
 ident=json.load(open(d/'meta.json'))['pr']
 assert len(doc)>145 and len(imports)<1600 and len(api)<2000,(k,len(api),len(imports))
 rows.append(dict(key=k,repo=ident.rsplit('-',1)[0].replace('__','/'),text=doc,context=api+'\nImports: '+imports))
sg=list(map(json.loads,open(D/'.sg.jsonl')))
assert len(sg)==len(rows)==28
merged=[v for pair in zip(sg,rows) for v in pair]
with (D/'抽样清单-12-20.csv').open('w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','repo','previous_pilot','sha256'])
 for r in merged:
  k=r['key']
  w.writerow([k,r['repo'],int(k in oldsg or k in [f'{i:04}-000' for i in oldte]),hashlib.sha256((r['text']+r['context']).encode()).hexdigest()])
(D/'.inputs').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in merged))
