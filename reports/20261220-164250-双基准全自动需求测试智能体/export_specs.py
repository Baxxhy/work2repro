import json,sys
for a in map(json.loads,open('data/full_set.jsonl')):
 if not a['instance_id'].startswith('pydantic__'):continue
 i=a['instance_id'].split('.')[2]
 s=a['spec']
 print(json.dumps(dict(key=i+'_'+s['spec_id'],repo='pydantic/pydantic',text=s['text'],context='Pydantic v2. '+i.replace('test_','').replace('_',' ')+' module. Python 3.11.')))

