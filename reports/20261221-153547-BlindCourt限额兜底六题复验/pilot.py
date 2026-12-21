from replay import *
from blindcourt.roles import blind_packet
from blindcourt.models import EpistemicPartition
old=next(D.parent.glob('20261221-142802-*'))
keys=[next(k for k in plan['contest'] if k.startswith('astropy__')),'0008-001','0339-002','0650-000',plan['smoke'][2],'0007-000']
def draft(k,mode):
    return read(old/'.work'/k/(mode+'-full.json'))['draft']
class Live(Trial):
    def __init__(self,k,mode):
        super().__init__(k,'quick',mode)
        self.sg=sg(k)
        self.context_calls=blind_packet(BlindSpecInput(k,db[k]["text"],["target"]) if sg(k) else spec(k),EpistemicPartition(),draft(k,mode)).calls_json
    def build_blind_epistemic_partition(self,s):
        msg=EXTRACT+""" Extract compact rules prioritizing up to 5 checkable behaviors for supplied calls including invalid calls with explicitly required exceptions. Use EXACT receiver and argument spelling from the calls. For a condition that is hard to express, use a concrete argument guard e.g. len(args)==0 or args == (1,) and bind only that example. No imports. Do not conflate the returned object with one of its fields. No assertions are provided."""
        return unpack(json.loads(self._invoke(msg+json.dumps(dict(requirement=s.requirement,entries=s.entry_points,calls=self.context_calls,sg=self.sg)))))
def warm(k):
    m='masked' if sg(k) else 'aware'
    b=Live(k,m);p=b.build_blind_epistemic_partition(spec(k));stamp(k,len(p.must_hold),b.context_calls[:140])
if __name__=='__main__':
    with ThreadPoolExecutor(6) as t:list(t.map(warm,keys))
