import itertools
import unittest
from build import suite
from choose import solve,coverage,normalize,expression

H=dict(guard='x1 == 1',original='x0 == 1',mutated='False')
RAW="""def target(a,b):return a and b
def make(p):return dict(args=tuple(map(bool,p)),kwargs={})
def readback(case):return [int(x) for x in case['args']]
def observe(case):return target(*case['args'],**case['kwargs'])
def accept(y,p):return y==bool(p[0] and p[1])
"""
class Tests(unittest.TestCase):
    def setUp(self):
        self.initial=[[0,0],[1,0],[0,1]]

    def test_separate(self):
        new,m=solve([2,2],self.initial,[H])
        self.assertIn([1,1],new)
        self.assertEqual(len(set(map(tuple,new))),3)
        self.assertEqual(coverage([H],new),[0])
        self.assertEqual(coverage([H],self.initial),[])
        self.assertEqual(m['status'],'sat')
        self.assertEqual(sum(x!=y for a,b in zip(new,self.initial) for x,y in zip(a,b)),1)

    def test_equivalent(self):
        for rule in [dict(H,guard='False'),dict(H,mutated='x0 == 1')]:
            self.assertEqual(solve([2,2],self.initial,[rule])[0],self.initial)

    def test_already_covered(self):
        self.assertEqual(solve([2,2],self.initial,[dict(H,guard='True')])[0],self.initial)

    def test_unsupported(self):
        bad=dict(H,original="open('secret')")
        new,m=solve([2,2],self.initial,[bad,H])
        self.assertIn([1,1],new)
        self.assertEqual(len(m['errors']),1)
        self.assertEqual(solve([2,2],self.initial,[bad])[0],self.initial)

    def test_minimal(self):
        self.assertEqual(normalize([[1],[1],[3]],[2]),([[1],[0]],1))
        self.assertEqual(normalize(self.initial,[2,2]),(self.initial,0))

    def test_compare_exhaustive(self):
        goals=[H,dict(H,guard='x0==0',original='x1==0'),dict(H,guard='x0==0',original='x1==1')]
        new,m=solve([2,2],self.initial,goals)
        optimum=max(len(coverage(goals,a)) for a in itertools.combinations(itertools.product(range(2),repeat=2),3))
        self.assertEqual(len(coverage(goals,new)),optimum)

    def test_realization(self):
        for sg in (True,False):
            ns={}
            exec(suite(RAW,self.initial,sg),ns)
            if sg:
                for case in ns['build_cases']():
                    self.assertEqual(set(case),{'args','kwargs'})
                    ns['check_case'](case)
            else:
                for n in range(3):ns[f'test_case_{n}']()
            self.assertEqual([r['readback'] for r in ns['_TRACE'].values()],self.initial)
            self.assertTrue(all(r['decision'] for r in ns['_TRACE'].values()))

if __name__=='__main__':unittest.main()
