from replay import *
from blindcourt.roles import blind_packet
from blindcourt.models import EpistemicPartition
old=next(D.parent.glob('20261221-142802-*'))
def find(name):return next(k for k in plan['contest'] if name in k)
keys=[find('astropy__'),'0008-001','0339-002','0650-000','0007-000','0032-001','0059-000',find('test_arff_parser'),find('test_client_webhooks'),find('test_backend_registry'),plan['smoke'][2]]
def draft(k,mode):
    if k in keys[4:7]:return (T/'out'/k/'test_generated.py').read_text()
    return read(old/'.work'/k/(mode+'-full.json'))['draft']
class Live(Trial):
    def __init__(self,k,mode):
        super().__init__(k,'quick',mode)
        self.sg=sg(k)
        self.context_calls=blind_packet(BlindSpecInput(k,db[k]["text"],["target"]) if sg(k) else spec(k),EpistemicPartition(),draft(k,mode)).calls_json
    build_blind_epistemic_partition=CodexCLIBackend.build_blind_epistemic_partition
def warm(k):
    b=Live(k,'masked' if sg(k) else 'aware')
    p=b.build_blind_epistemic_partition(spec(k));stamp(k,len(p.must_hold))
if __name__=='__main__':
    with ThreadPoolExecutor(6) as t:list(t.map(warm,keys))
