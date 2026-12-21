import unittest
from identify import expr,table,distinguish
from pairing import diagnosis,suite,pair
class Checks(unittest.TestCase):
    def test_lean(self):
        spec={'features':['first','second'],'rules':[dict(yes=y,no='not ('+y+')') for y in ('p0 and p1','p0','p1','True')]}
        t=table(spec)
        self.assertEqual(len(t),4)
        self.assertEqual({r['bits'] for r in distinguish(t)},{'01','10'})
        spec['rules']=[dict(yes='p0',no='False')]*3
        self.assertEqual(table(spec)[0]['answers'],['?']*3)
    def test_closed_grammar(self):
        with self.assertRaises(ValueError):expr('weird(p0)',2)
    def test_probe(self):
        body="""SCENES=[{'input':'n','schema':'array'},{'input':'m','schema':'array'},{'input':'p','schema':'array'}]
def target():return [1,2]
def observe(c):return target()
def make(i):return {'args':(), 'kwargs':{}}
def accept(i,y):return """
        c=pair([dict(i=0,good=[1,2],variant=[2,1],supported=True)],[dict(i=0,bad=[1,3],supported=True)])
        self.assertIn('unstable',diagnosis(body+'y==[1,2]',c)[0]['issues'])
        self.assertIn('collision',diagnosis(body+'len(y)==2',c)[0]['issues'])
        self.assertTrue(diagnosis(body+'sorted(y)==[1,2]',c)[0]['ok'])
        ns={}
        exec(suite(body+'sorted(y)==[1,2]',True),ns)
        for case in ns['build_cases']():
            self.assertEqual(set(case),{'args','kwargs'})
            ns['check_case'](case)
