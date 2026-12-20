import json,ast,collections,sys
from pathlib import Path as P
base=P('../native-full291-retry59-1214/merged291')
out={}
for r in map(json.loads,open('../data/full_set.jsonl')):
 i=r['instance_id']
 if not i.startswith(('mlflow__','pandas-dev__','pypa__','pydantic__')):continue
 k=i+'_'+r['spec']['spec_id']
 f=base/'baseline_output/local_codex_gpt-6-luna'/(k+'.json')
 if not f.is_file():continue
 a=json.load(f.open());c=next(iter(a['certificates'].values()))['code']
 out[k]=dict(text=r['spec']['text'],code=c,entry=[(m['file'],m.get('function')) for m in r['spec'].get('code_mapping',[])])
print(json.dumps(out))
