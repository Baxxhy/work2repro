"""Separate opening a file descriptor from actually reading file bytes."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import runtime_receipt as receipts


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('buildctl_probes','sdk','deps','output'):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    bc=receipts.load('sandbox_ref',args.buildctl_probes.resolve())
    receipts.FOLLOW_IO=True
    def run(work,argv):
        return bc.scoped(work,args.sdk.resolve(),args.deps.resolve(),argv)
    rows=[]
    for name,command in [('opened_only','exec 3< fixture.txt'),('read_bytes','cat fixture.txt > /dev/null')]:
        for repeat in range(1,5):
            with tempfile.TemporaryDirectory() as d:
                w=Path(d)
                shutil.copyfile('/bin/sh',w/'observer')
                (w/'observer').chmod(0o755)
                (w/'fixture.txt').write_text('fixture contents\n')
                x=receipts.run_receipt(run,w,('observer','fixture.txt'),['./observer','-c',command])
                assert x['traced_exec']==1 and x['exit']==0
                m=x['files']['fixture.txt']
                assert m['read']==1 and m['write']==0
                assert (m['read_bytes']>0)==(name=='read_bytes')
                assert (m['stable_read_digest'] is not None)==(name=='read_bytes')
                rows.append(dict(scenario=name,repeat=repeat,**x))
    args.output.write_text(json.dumps(rows,indent=2)+'\n')
