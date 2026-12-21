import unittest
from results import grade,paired
def result(status,observed):
    return dict(tests={'0':status},trace={'0':dict(digest=observed,readback=[0],decision=status=='pass')})
class MetricTest(unittest.TestCase):
    def test_change_not_a_hit(self):
        r,_=grade('a__b_S1',{'gold':result('pass','a'),'S1':result('pass','b')},[[0]])
        self.assertTrue(r['changed_view'])
        self.assertFalse(r['strict'])
    def test_wrong_reference(self):
        r,_=grade('a__b_S1',{'gold':result('reject','a'),'S1':result('pass','b')},[[0]])
        self.assertFalse(r['changed_view'] or r['strict'])
    def test_cross_rejection(self):
        r,_=grade('a__b_S1',{'gold':result('pass','a'),'S1':result('reject','b'),'S2':result('reject','b')},[[0]])
        self.assertTrue(r['changed_view'] and r['hit'])
        self.assertFalse(r['strict'])
    def test_raises_before_observation(self):
        status={'base':dict(tests={'test_case_0':'failed'},trace={'0':{'call_error':'ValueError'}}),
                'head':dict(tests={'test_case_0':'passed'},trace={'0':{'digest':'aaa'}})}
        r,_=grade('000',status,[[0]])
        self.assertTrue(r['strict'] and r['unhandled'])
        self.assertFalse(r['changed_view'] or r['asserted'])
    def test_exact_sign(self):
        self.assertEqual(paired([{'a_s':1,'b_s':0}]*5,'a','b','s'),[5,0,0,0.0625])
