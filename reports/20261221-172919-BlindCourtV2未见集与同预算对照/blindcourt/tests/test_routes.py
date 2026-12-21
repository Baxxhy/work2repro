import unittest
from blindcourt.agent import run
from blindcourt.projection import project
from blindcourt.native import run as inside
from blindcourt.ledger import label

class Routes(unittest.TestCase):
    def test_contract(self):
        source="""__all__ = ['C']
VALUE=42
@dataclass
class C:
    field:int=4
    @classmethod
    def m(cls, a:int=1) -> int:
        "visible"
        return secret
async def go():
    return secret
"""
        header=project(source)
        self.assertNotIn('secret',header)
        self.assertIn('visible',header)
        self.assertIn('field: int = 4',header)
        self.assertIn('__all__',header)
        self.assertIn('@classmethod',header)
    def test_sentinel(self):
        for x,expected in [(0,'Unreached-Target'),(1,'Broken-Setup')]:
            event=dict(entered=0,calls=x,status='pass' if x==0 else 'error')
            self.assertEqual(label(dict(real=event),True),expected)
    def test_two_cases(self):
        spec=dict(P={'a':'on'},Q={'b':'out'},rules=[dict(pre='a',post='b',quote='on'),dict(pre='not a',post='not b',quote='off')])
        def cases(fix):
            return dict(pre='def target(a):return a',cases=[
                dict(id='test_a',x={'a':True},rule=0,make='dict(args=(True,))',body='assert target(*case["args"])' if not fix else 'pass'),
                dict(id='test_b',x={'a':False},rule=1,make='dict(args=(False,))',body='assert not target(*case["args"])' if fix else 'target(*case["args"])')])
        source='def applies(a):return True\ndef good(a):return a\ndef bad(a):return not a\ndef observe(r,e,a,k):return {"b":r}'
        probes=[dict(rule=i,x={'a':v},good={'b':v},bad={'b':not v},source=source) for i,v in enumerate([True,False])]
        answers=[spec,dict(answers=[],issues=[]),cases(False),dict(probes=probes),cases(True)]
        class Fake:
            n=0
            def ask(self,instruction,data):
                self.n+=1
                return answers.pop(0)
        def execute(jobs):return {k:inside(dict(sg=True,**v)) for k,v in jobs.items()}
        result=run(Fake(),dict(requirement='on off'),True,execute)
        self.assertEqual(result['accepted'],1)
        self.assertEqual(result['calls'],5)
        self.assertIn('assert target',result['code'])
        self.assertIn('assert not target',result['code'])
    def test_numbering(self):
        from blindcourt.agent import plan
        spec=dict(P={'a':'on'},Q={'b':'output'},rules=[dict(pre='a',post='b',quote='on')])
        calls=[]
        def ask(prompt,data):
            calls.append(prompt)
            if len(calls)==1:return spec
            return {'answers':[dict(index=i+1,verdict='unknown',quote='on') for i,_ in enumerate(data['questions'])]}
        _,m=plan(ask,dict(requirement='on'))
        self.assertEqual(len(calls),2)
        self.assertEqual(m['reviewed'],len(m['questions']))
