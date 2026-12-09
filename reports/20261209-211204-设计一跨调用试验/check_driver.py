"""Exercise the compiled date family with SpecGuardBench's own factory driver."""
import json
from pathlib import Path
import sys
import tempfile

from shared_choice import attach
from eval_pipeline.factory_oracle_driver import replay

decision=json.loads(Path(sys.argv[1]).read_text().splitlines()[0])
second=decision['table']['inputs'][1]
out=[]
for first,last in [(0,0),(1,1),(0,1),(1,0)]:
    code=f"""class Parser:
    def parse(self,s):
        a,b=s.split('/')
        policy={last} if s=={second!r} else {first}
        month,day=(b,a) if policy==0 else (a,b)
        return '2024-'+month+'-'+day
target=Parser().parse
def build_cases():
    yield {{'args': ('01/01',), 'kwargs': {{}}}}
def check_case(case):
    assert target(*case['args'])=='2024-01-01'
"""
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'certificate.py'
        p.write_text(attach(code,decision))
        res=replay(str(p),testbed=tmp)
        out.append(dict(policies=[first,last],kind=res['kind'],seen=res['cases_seen'],error=res['error']))
print(json.dumps(out))
assert [r['kind'] for r in out]==['passed','passed','assertion','assertion'] and all(r['seen']==2 for r in out)
