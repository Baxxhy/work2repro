from shared_choice import attach,compile_choice
from fv_gate import ask
import json,sys
from pathlib import Path
spec="On one parser instance, all calls share one date convention, either DD/MM or MM/DD. parse(s) accepts a day/month or month/day string in year 2024 and returns the ISO YYYY-MM-DD string."
inputs=['03/04','05/06']
def parse(s,policy):
    a,b=s.split('/')
    month,day=(b,a) if policy==0 else (a,b)
    return '2024-'+month+'-'+day
query=lambda prompt,data:ask(Path.home()/'.local/bin/codex','gpt-6-luna',prompt,data)
d=compile_choice(dict(requirement=spec,target_signatures=['def parse(s: str) -> str:']),query)
print(json.dumps(d),flush=True)
if d['status']!='eligible':sys.exit(2)
table=d['table']
assert all({parse(x,0),parse(x,1)}=={row[i] for row in table['rows']} for i,x in enumerate(table['inputs']))
out=[]
for i in range(2):
 for j in range(2):
    f=lambda x:parse(x,i if x==table['inputs'][0] else j)
    ns={'fn':f}
    exec(attach('target=fn\ndef build_cases():\n    yield from ()\ndef check_case(case):\n    pass\n',d),ns)
    try:ns['check_case'](next(ns['build_cases']())); passed=True
    except AssertionError:passed=False
    out.append(dict(policies=[i,j],passed=passed))
    assert passed==(i==j)
print(json.dumps(out))
