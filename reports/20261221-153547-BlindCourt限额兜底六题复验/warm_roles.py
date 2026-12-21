from pilot import *
from blindcourt.epistemic import ThreeValuedEpistemicKernel
from blindcourt.keyset import literal_alignment
def side(k):
    m='masked' if sg(k) else 'aware'
    b=Live(k,m)
    for _ in range(160):
        if list(path(k).glob('*.json')):break
        time.sleep(2)
    p=ThreeValuedEpistemicKernel().filter_and_certify(spec(k),b.build_blind_epistemic_partition(spec(k)))
    for c in p.must_hold:
        change=literal_alignment(c)
        if change:
            for x,v in change.items():setattr(c,x,v)
            break
    req=blind_packet(spec(k),p,draft(k,m))
    for pos in [True,False]:
        w=b.propose_side(req,pos)
        stamp(k,pos,len(w))
if __name__=='__main__':
    with ThreadPoolExecutor(6) as t:list(t.map(side,keys))
