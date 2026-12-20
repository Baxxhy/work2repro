from score import *
obs=load_states('SG');picked={}
sel=read('反例与选例')
for group,version,rows in map(json.loads,open('SG三例复验-12-20.jsonl')):
 for k,x in rows.items():
  assert (k,version) not in picked
  expected=[obs[k][version]['grid'][i] for i in sel[k]['arms']['formal']]
  picked[k,version]=x['formal']
  assert x['formal']==expected,(k,version,expected,x)
assert len(picked)==122
print('SG standalone formal replay agrees for 366/366')
for k in obs:
 assert json.load(open('SG_formal.json'))[k]['formal']==(Path('.suites')/k/'test_formal.py').read_text()
