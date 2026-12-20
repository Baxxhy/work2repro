"""Generate or replay tests with no benchmark-specific constraints or templates."""
from compete import *
from solve import GRID,select
from agent import sha,dump
def module(src,indices):
 code=src+'\n'+'\n'.join('def test_point_%02d():\n    check(%d, %d)\n'%(n,*GRID[n]) for n in indices)
 compile(code,'tests','exec')
 return code
def materialize(r):
 src=parse(r['family']);h=hypotheses(json.dumps(r['models']));sel=pick(json.dumps(r['choice']))
 trace=select(h,sel)
 codes={a:module(src,t) for a,t in trace['arms'].items()}
 codes['free']=free(r['free']);codes['grid']=module(src,range(16))
 trace['digests']={a:sha(s) for a,s in codes.items()}
 return codes,trace
def generate(row,folder):
 src=design(folder,row)
 return dict(family=src,**{k:infer(folder,row,src,k) for k in stages})
def writecodes(path,codes):
 path.mkdir(exist_ok=True,parents=True)
 for a,s in codes.items():(path/('test_'+a+'.py')).write_text(s)
if __name__=='__main__':
 import argparse
 ap=argparse.ArgumentParser()
 ap.add_argument('--requirement',required=True,type=Path)
 ap.add_argument('--context',default='')
 ap.add_argument('--draft',type=Path)
 ap.add_argument('--out',type=Path,required=True)
 a=ap.parse_args()
 row=dict(text=a.requirement.read_text(),context=a.context,seed=a.draft.read_text() if a.draft else '')
 r=generate(row,a.out/'.cache')
 codes,trace=materialize(r)
 writecodes(a.out,codes)
 dump(a.out/'trace.json',dict(generated=r,decision=trace))
