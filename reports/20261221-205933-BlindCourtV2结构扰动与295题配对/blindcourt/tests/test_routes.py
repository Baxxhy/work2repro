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
    def test_native_budget(self):
        class Stub:
            n=0
            def ask(self,ins,data):
                self.n+=1
                if ins.startswith("PYTHON"):
                    return dict(python="def test_x():assert sample()")
                if 'questions' in data:return dict(answers=[],issues=[])
                return dict(P={'a':'on'},Q={'b':'out'},rules=[dict(pre='a',post='b',quote='on')])
        def events(jobs):
            return dict(real=dict(items=dict(test_x=dict(entered=1,status='pass'))),
                        mutate=[dict(items=dict(test_x=dict(injected=1,status='reject')))])
        for arm in ['full','codex','no_runtime','no_matrix','blackbox','no_ledger']:
            v=run(Stub(),dict(requirement='on'),False,events,arm)
            self.assertTrue(v['code'])
            self.assertLessEqual(v['calls'],6)
