import unittest, tempfile, json, ast
from pathlib import Path
from bridge import distinguish, classify, review
from runner import run, suite, probes
from unittest.mock import patch

CASE=dict(type='int',rule='y >= 8',alternative='y > 8',input='x',observe='length')
ROWS=[dict(i=0,rule='y >= 8',witnesses=[
    dict(value=8,verdict='allow'),dict(value=7,verdict='reject'),
    dict(value=9,verdict='unknown')])]
RAW="def accept_0(y): return y > 8\ndef observe_0(): return 8"
FIX=RAW.replace('> 8','>= 8')

class Tests(unittest.TestCase):
    def test_boundary(self):
        d=distinguish(CASE)
        self.assertTrue(d['different'])
        self.assertEqual(d['values'][0],8)
        self.assertFalse(distinguish(dict(CASE,alternative='y > 7'))['different'])

    def test_unsupported(self):
        self.assertFalse(distinguish(dict(CASE,rule='open("secret")'))['solved'])
        self.assertEqual(classify(CASE,True),'unknown')
        self.assertEqual(classify(dict(CASE,domain='y >= 0'),-1),'unknown')

    def test_types(self):
        for t,rule,v in [('bool','not y',False),('str','y == "OK"','OK'),('real','1.1 <= y <= 1.3',1.2)]:
            self.assertEqual(classify(dict(type=t,rule=rule),v),'allow')

    def test_unknown_is_not_approval(self):
        positives,conflicts=review([CASE],ROWS)
        self.assertEqual([w['value'] for w in positives],[8,7])
        self.assertFalse(conflicts)

    def test_compilation(self):
        # Only these hand-authored, self-contained fixtures execute on the host.
        ans={}
        exec(suite(FIX,False),ans)
        ans['test_case_0']()
        sg="def target(a):return a\ndef make_0():return dict(args=(8,),kwargs={})\n"+FIX.replace(
            'observe_0(): return 8','observe_0(case): return target(*case["args"], **case["kwargs"])')
        exec(suite(sg,True),ans)
        c=ans['build_cases']()[0]
        self.assertEqual(set(c),{'args','kwargs'})
        ans['check_case'](c)

    def test_blind_and_correct(self):
        def fake(folder,n,inst,data,is_json=True):
            if n==1:return {'cases':[dict(CASE,rule='y > 8',alternative='y >= 8')]}
            if n==2:
                self.assertNotIn('candidate',data)
                self.assertNotIn('rule',data['questions'][0])
                return {'reviews':ROWS}
            if n==3:return RAW
            self.assertEqual(data['review']['challenges'][0]['value'],8)
            return FIX
        def judge(raw,ws):
            return [dict(w,actual=w['verdict'] if raw==FIX else 'reject') for w in ws]
        with tempfile.TemporaryDirectory() as path:
            self.assertEqual(run({'benchmark':'TE'},Path(path),'full',fake,judge),'revised')
            log=json.loads(Path(path,'audit.json').read_text())
            self.assertEqual(len(log['updated']),1)
            self.assertEqual(log['after'][0]['actual'],'allow')

    def test_refuse_weakened(self):
        def fake(folder,n,inst,data,is_json=True):
            return [{'cases':[CASE]},{'reviews':ROWS},FIX,RAW][n-1]
        def judge(raw,ws):
            return [dict(w,actual=w['verdict'] if raw==FIX else 'reject') for w in ws]
        with tempfile.TemporaryDirectory() as path:
            note=run({'benchmark':'TE'},Path(path),'full',fake,judge)
            self.assertIn('lost',note)
            self.assertIn('>=',Path(path,'test_delivery.py').read_text())

if __name__=='__main__':unittest.main()
