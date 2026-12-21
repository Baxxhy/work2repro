"""Exercise real pytest, parametrization, custom fixture, typed call selection and SG factory."""
from pathlib import Path
import tempfile,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from blindcourt.runtime import docker_runtime
from blindcourt.models import WitnessCase
img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);root.chmod(0o755)
    (root/'conftest.py').write_text('import pytest\n@pytest.fixture\ndef offset(): return 1\n')
    code="""import pytest
class E:
    def f(self,x):return x
a,b=E(),E()
@pytest.mark.parametrize('n',[1,2])
def test_score(n,offset):
    assert offset==1
    assert b.f(1)==1
    assert a.f(n)==n
"""
    w=WitnessCase('w','C','y_minus','a.f','2','demo','1')
    rt=docker_runtime(img,root)
    raw=rt.replay(code)
    print('baseline',raw,flush=True)
    assert len(raw['items'])==2 and all(v[0]=='pass' for v in raw['items'].values())
    a=rt.replay(code,w);print('bound',a,flush=True)
    assert [x[0] for x in a['items'].values()]==['reject','unknown']
    assert all(v[0]=='unknown' for v in rt.replay(code.replace("assert a.f(n)==n","if False: assert a.f(n)==n"),w)['items'].values())
    rt=docker_runtime(img,root,True)
    factory="""def target(x):return x
def build_cases():return [{'args':(i,),'kwargs':{}} for i in (1,2)]
def check_case(case):assert target(*case['args'],**case['kwargs'])==case['args'][0]
"""
    w.target_symbol='target'
    b=rt.replay(factory,w);print('factory',b,flush=True)
    assert [x[0] for x in b['items'].values()]==['reject','unknown']
    print('PASS')
