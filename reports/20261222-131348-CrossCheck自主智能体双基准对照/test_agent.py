import unittest
from confront import blind,pool,replay,inject,links
class Checks(unittest.TestCase):
    def test_unknown(self):
        rows=[dict(fact='size',requires='large',quote='big'),dict(fact='size',quote='small')]
        self.assertFalse(links('big small',rows))
        rows[1]['excludes']=['large']
        self.assertEqual(len(links('big small',rows)),1)
        self.assertFalse(links('big',rows))
    def test_swaps(self):
        code='judge("a",1,"x",1,lambda x:x>0)\njudge("b",2,"x",2,lambda x:x==2)'
        ns={}
        exec(inject(code),ns)
        info=dict(task=dict(text='equal input'),code=code,run=dict(trace=ns['_TRACE']))
        v=blind(info)
        self.assertNotIn('code',v)
        self.assertNotIn('actual',str(v))
        table=dict(a=dict(good=1,quote='equal input',reject_from=['b'],why='unequal'),b=dict(good=2,quote='equal input',reject_from=['a'],why='unequal'))
        exec(inject(code,pool(v,table)),ns)
        r=replay(info,dict(trace=ns['_TRACE']))
        self.assertEqual([t['accepted'] for t in r if t['role']=='cross'],[True,False])
    def test_sg(self):
        ns={}
        exec(inject('from __future__ import annotations\ndef build_cases(): return [dict(args=(),kwargs={})]'),ns)
        self.assertEqual(set(ns['build_cases']()[0]),{'args','kwargs'})
if __name__=='__main__':unittest.main()
