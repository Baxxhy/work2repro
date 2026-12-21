import ast,unittest
from blindcourt.matrix import matrix,certify
from blindcourt.ledger import merge,label,check_case,assemble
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
        self.assertTrue(certify(self.s,'on off',{'a':True},{'b':True},{'b':False},0))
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
    def test_exclusion(self):
        self.s['undef']='a'
        self.assertRaises(ValueError,check_case,self.c,True,'on off',self.s)
    def test_native(self):
        src=assemble('def target(a):return a',[self.c],True)
        obs={}
        for m in ('good','bad'):
            d=dict(sg=True,mode=m,code=src,probe=dict(good={'b':True},bad={'b':False},source='def applies(a):return a\ndef good(a):return True\ndef bad(a):return False\ndef observe(r,e,a,k):return {"b":r}'),monitor=True)
            obs[m]=run(d)['items']['0']
        self.assertEqual(label(obs,False),'Verified')
        obs['bad']['status']='pass'
        self.assertEqual(label(obs,False),'Vacuous')
        obs['good']['invalid']=True
        self.assertEqual(label(obs,False),'Unknown')
    def test_lock(self):
        self.assertEqual(merge(1,2,'Protected-F2P','Verified'),1)
        self.assertEqual(merge(1,2,'Vacuous','Verified'),2)
