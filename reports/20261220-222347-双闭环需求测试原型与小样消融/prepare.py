"""Public documents only. No version labels, scores, test reference or target implementation."""
from pathlib import Path
import json,hashlib,csv
root=Path(__file__).resolve().parents[2]
TE='0001-000 0008-000 0034-000 0059-000 0170-000 0253-000 0394-000 0395-001'.split()
SG='test_deprecated_fields_S15 test_deprecated_fields_S17 test_deprecated_fields_S18 test_deprecated_fields_S21 test_titles_S16 test_titles_S19 test_pipeline_S5 test_experimental_arguments_schema_S3'.split()
def build():
 rows={}
 for k in TE:
  t=(root/'benchmarks/testexplora-local/out'/k/'prompt.txt').read_text()
  doc=t.split('## Documentation',1)[1].split('## Requirements for the generated unit tests',1)[0].strip()
  api=t.split('## Test Entry Points',1)[1].split('## Documentation',1)[0].strip()
  imports=t.split('```python')[-1].split('<generated')[0].strip()
  rows[k]=dict(context=api+'\nImports: '+imports,text=doc)
 f=Path('../20261220-164250-双基准全自动需求测试智能体/.inputs')
 for r in map(json.loads,f.open()):
  if r['key'] in SG:rows[r['key']]={m:r[m] for m in ['context','text']}
 assert set(rows)==set(TE+SG)
 Path('.inputs').write_text(json.dumps(rows,ensure_ascii=False))
 with open('样本-12-20.csv','w') as fp:
  w=csv.writer(fp,lineterminator='\n');w.writerow(['task','context_chars','doc_chars','hash'])
  for k,r in rows.items():
   w.writerow([k,len(r['context']),len(r['text']),hashlib.sha256(json.dumps(r,ensure_ascii=False).encode()).hexdigest()])
if __name__=='__main__':build()
