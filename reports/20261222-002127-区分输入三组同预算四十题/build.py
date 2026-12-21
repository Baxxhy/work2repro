"""Build three parameterizations of an identical executable test. No target implementation needed."""
from pathlib import Path
import hashlib, json
from model import save
from plan import read
from choose import normalize,solve,coverage

TE="""
def _exercise(i):
    case=make(_POINTS[i])
    _judge(i,case)
"""
SG="""
_INDEX={}
def build_cases():
    result=[]
    for i,p in enumerate(_POINTS):
        case=make(p)
        _INDEX[id(case)]=i
        result.append(case)
    return result

def check_case(case):
    _judge(_INDEX[id(case)],case)
"""
COMMON="""
_TRACE={}
def _judge(i,case):
    import hashlib,json
    row=_TRACE[str(i)]={}
    try:
        props=list(readback(case))
        row['readback']=[int(v) if v is not None else None for v in props]
    except Exception as e:
        row['readback_error']=type(e).__name__
    try:
        y=observe(case)
    except BaseException as e:
        row['call_error']=type(e).__name__
        raise
    try:
        value=json.dumps(y,ensure_ascii=False,sort_keys=True,default=repr)
    except Exception:
        value=repr(y)
    row['digest']=hashlib.sha256((type(y).__name__+value).encode()).hexdigest()
    row['preview']=value[:180]
    row['decision']=bool(accept(y,_POINTS[i]))
    assert row['decision']
"""

def suite(driver,points,sg):
    src=driver.rstrip()+'\n\n_POINTS='+repr(list(map(tuple,points)))+'\n'+COMMON
    if sg:return src+SG
    return src+TE+''.join(f'\ndef test_case_{i}():\n    _exercise({i})\n' for i in range(len(points)))

def outputs(folder,sg):
    space=read(folder/'space/result.json')
    driver=read(folder/'driver/result.json')
    sizes=[len(a['options']) for a in space['axes']]
    assert sizes and min(sizes)>0
    picks,fix={},{}
    for arm in ['direct','mutation']:
        data=read(folder/arm/'result.json')
        picks[arm],fix[arm]=normalize(data['selection']['inputs'],sizes)
    rules=data['plan'].get('mutants',[])
    picks['z3'],log=solve(sizes,picks['mutation'],rules)
    theory={a:coverage(log['valid'],p) for a,p in picks.items()}
    trials={a:suite(driver,points,sg) for a,points in picks.items()}
    meta=dict(sizes=sizes,picks=picks,padding=fix,solver=log,theory=theory)
    try:compile(trials['direct'],'<candidate>','exec')
    except SyntaxError as e:meta['syntax']=str(e)
    return trials,meta

def main():
    locked,record={},{}
    for k in Path('sample.txt').read_text().split():
        folder=Path('.runs',k)
        tests,info=outputs(folder,'__' in k)
        locked[k]=tests
        info['requests']={}
        for tag,steps in dict(space=[1],driver=[2],direct=[3,4],mutation=[3,4]).items():
            info['requests'][tag]=[{x:read(folder/tag/f'{n}.json')[x] for x in ('hash','seconds')} for n in steps]
        info['sha256']={a:hashlib.sha256(t.encode()).hexdigest() for a,t in tests.items()}
        record[k]=info
    for name,data in [('冻结测试-12-22.json',locked),('输入方案-12-22.json',record),('.cache/locked.json',locked)]:
        if Path(name).exists():assert read(name)==data
        else:save(name,data)
    print('frozen',len(locked),'tasks')
if __name__=='__main__':main()
