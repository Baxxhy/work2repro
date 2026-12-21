import ast,unittest
from blindcourt.matrix import matrix
from blindcourt.ledger import decode,label,assemble,verdict
from blindcourt.projection import project
from blindcourt.native import run

class Tests(unittest.TestCase):
    def setUp(self):
        self.s=dict(P={'a':'switch'},Q={'b':'output'},rules=[dict(pre='a',post='b',quote='on'),dict(pre='not a',post='not b',quote='off')])
        self.c=dict(id='test_state',body='assert target(*case["args"])',make='dict(args=(True,),kwargs={})',x={'a':True},rule=0)
    def test_pair(self):
        m=matrix(self.s,'on off')
        self.assertEqual(len(m['rows']),1)
        self.assertEqual(len(m['rows'][0]['states']),2)
        self.assertEqual(m["rows"][0]["factor"],"a")
    def test_open(self):
        self.s['rules'].pop()
        self.assertIsNone(matrix(self.s,'on')['rows'][0]['factor'])
    def test_impossible(self):
        self.s['rules'][1]['pre']='a'
        self.assertRaises(ValueError,matrix,self.s,'on off')
    def test_body(self):
        header=project('class Data:\n x:int=2\n @staticmethod\n def go(a=3):\n  "doc"\n  return SECRET')
        self.assertNotIn('SECRET',header)
        self.assertIn('doc',header)
        self.assertIn('@staticmethod',header)
    def test_partial(self):
        self.s['rules'][0]['quote']='on now'
        m=matrix(self.s,'on\n   now')
        self.assertTrue(m['complete'])
        self.assertEqual(m['discarded'],1)
    def test_missing_metadata(self):
        pre,cases,_=decode("def test_ok(): assert 1",False)
        self.assertTrue(assemble(pre,cases,False))
    def test_sg(self):
        pre,cases,_=decode("""def target(x):return x
def make_left():return {'args':(1,), 'kwargs':{}}
def test_left(case):assert target(*case['args'])==1
def make_right():return {'args':(2,), 'kwargs':{}}
def test_right(case):assert target(*case['args'])==2""",True)
        code=assemble(pre,cases,True)
        space={}
        exec(code,space)
        batch=space['build_cases']()
        self.assertEqual(len(batch),2)
        for case in reversed(batch):
            self.assertEqual(set(case),{'args','kwargs'})
            space['check_case'](case)
        rows=run(dict(code=code,sg=True,monitor=True,mutation=0))
        self.assertTrue(all(r['injected']==1 and r['status']=='reject' for r in rows['items'].values()))
    def test_setup(self):
        for x,expected in [(0,'Unreached-Target'),(1,'Broken-Setup')]:
            event=dict(entered=0,calls=x,status='pass' if x==0 else 'error')
            self.assertEqual(label(event,{},'',{},False,[],None),expected)
    def test_observed(self):
        r=dict(status='reject',observed=[dict(b=False)])
        self.assertEqual(verdict(self.s,'on off',dict(a=True),r),'Protected-F2P')
        self.assertEqual(verdict(self.s,'on off',dict(a=False),r),'Over-Constrained')
    def test_recursion_and_method(self):
        from unittest.mock import patch
        class A:
            def f(self,x):return self.f(x-1) if x else 1
        from blindcourt import native
        source="""def target(x):return obj.f(x)
def build_cases():return [dict(args=(2,),kwargs={})]
def check_case(case):assert target(*case['args'])==1"""
        import builtins
        with patch.object(builtins,'obj',A(),create=True),patch.object(native,'locate',return_value=(A,'f',A.f)):
            r=run(dict(sg=True,monitor=True,entries=['x'],code=source))
            self.assertEqual(r['items']['0']['entered'],1)
            self.assertEqual(r['items']['0']['status'],'pass')
    def test_mutation(self):
        from blindcourt.native import variations,observer
        self.assertIn(False,list(variations(True,[],False)))
        self.assertIn([],list(variations([1],[],False)))
        self.assertIsNone(observer('def observe_q(result,exc,args,kwargs):result.clear()'))
