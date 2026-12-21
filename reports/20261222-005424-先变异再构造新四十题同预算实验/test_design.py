import unittest
from separate import separate,sufficient,compile_rule,confirmed
from construct import design

def rule(**kw):
    return dict(dict(facts={'a':'enabled','b':'rare case','c':'unrelated'},domain='True',guard='a',
                     original='b',mutated='False',assignment={'b':True}),**kw)

class Conditions(unittest.TestCase):
    def test_guard(self):
        a=separate(rule())
        self.assertEqual(a['z3'],{'a':True,'b':True})
        self.assertFalse(a['model_sufficient'])
    def test_dependencies(self):
        a=separate(rule(domain='not b or a'))
        self.assertEqual(a['z3'],{'b':True})
        self.assertTrue(a['model_sufficient'])
    def test_no_difference(self):
        a=separate(rule(mutated='b'))
        self.assertEqual(a['status'],'unsat')
        self.assertEqual(a['z3'],a['mutation'])
    def test_unknown(self):
        a=separate(rule(original='unknown'))
        self.assertEqual(a['status'],'unavailable')
    def test_no_eval(self):
        self.assertEqual(separate(rule(original='f(a)'))['status'],'unavailable')
    def test_readback(self):
        self.assertTrue(confirmed(rule(),dict(a=True,b=True,c=None)))
        self.assertFalse(confirmed(rule(),dict(a=True,b=None)))
        self.assertFalse(confirmed(rule(domain='not b'),dict(a=True,b=True)))
    def test_hidden(self):
        info=dict(design={'rules':[rule()]*3},ideas={'ideas':['example']*3})
        r=design(info,info)
        for b in r['briefs']['z3']:
            self.assertEqual(set(b),{'facts','idea','conditions'})
        self.assertNotEqual(r['briefs']['mutation'],r['briefs']['z3'])
    def test_equal(self):
        t=dict(design={},ideas={})
        r=design(t,t)
        self.assertEqual(r['briefs']['mutation'],r['briefs']['z3'])

from build import suite
class Protocol(unittest.TestCase):
    def test_factory(self):
        d={}
        exec(suite('def target(x):return x\ndef observe(c):return target(*c["args"])\ndef accept(y,c):return y>=0',
                   'def make(i): return dict(args=(i,),kwargs={})\ndef readback(i,c):return dict(empty=c["args"][0]==0)',True),d)
        for c in d['build_cases']():
            self.assertEqual(set(c),{'args','kwargs'})
            d['check_case'](c)
        self.assertFalse(d['_TRACE']['1']['readback']['empty'])
    def test_plain(self):
        d={}
        exec(suite('def target(x):return x\ndef observe(c):return target(*c["args"])\ndef accept(y,c):return y<2',
                   'def make(i): return dict(args=(i,),kwargs={})\ndef readback(i,c):return {}',False),d)
        d['test_case_0']()
        self.assertRaises(AssertionError,d['test_case_2'])

class Format(unittest.TestCase):
    def test_preamble(self):
        from build import extract
        code="import math\nvalue=math.pi"
        self.assertEqual(extract("Here’s the module.\n\n"+code),code)
        self.assertEqual(extract(code),code)
        self.assertEqual(extract("No code supplied."),"No code supplied.")
