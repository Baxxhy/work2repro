"""Production path: design the input domain, generate competing behaviors and synthesize a suite."""
import argparse
from pathlib import Path
from agent import dump
from family import design
from compete import infer
from run_agent import module
from solve import satisfy,optimize,RULE,GRID
def synthesize(row,out):
 cache=out/'.cache'
 src=design(cache,row)
 h=infer(cache,row,src,'models')
 valid,w=satisfy(h)
 masks=sorted(set(tuple(v) for v in w if v))
 selected=RULE if len(valid)<3 else optimize(valid,masks)
 witnesses=[dict(i=GRID[n][0],j=GRID[n][1],separates=[q for q,s in enumerate(w) if n in s]) for n in selected]
 out.mkdir(exist_ok=True,parents=True)
 (out/'test_formal.py').write_text(module(src,selected))
 dump(out/'evidence.json',dict(model=h,valid=valid,witnesses=w,selected=witnesses,fallback=len(valid)<3))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--requirement',type=Path,required=True)
 p.add_argument('--context',default='')
 p.add_argument('--draft',type=Path)
 p.add_argument('--out',type=Path,required=True)
 a=p.parse_args()
 synthesize(dict(text=a.requirement.read_text(),context=a.context,seed=a.draft.read_text() if a.draft else ''),a.out)
