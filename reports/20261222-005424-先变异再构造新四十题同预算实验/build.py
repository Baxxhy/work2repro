"""Compose a common executable oracle with scheme-specific real input construction."""
import ast,hashlib,json
from pathlib import Path
from plan import read,save

COMMON='''
_TRACE={}
def _judge(i,case):
    import hashlib,json
    row=_TRACE[str(i)]={}
    try:
        seen=readback(i,case)
        row['readback']={str(k):v if type(v)==bool else None for k,v in seen.items()}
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
    row['decision']=bool(accept(y,case))
    assert row['decision']
'''
SG='''
_INDEX={}
def build_cases():
    result=[make(i) for i in range(3)]
    for i,case in enumerate(result):_INDEX[id(case)]=i
    return result
def check_case(case):
    _judge(_INDEX[id(case)],case)
'''
TE=''.join(f'\ndef test_case_{i}():\n    _judge({i},make({i}))\n' for i in range(3))

def extract(src):
    """Keep complete code if there is one leading prose paragraph. Never synthesize missing code."""
    try:
        ast.parse(src)
        return src
    except SyntaxError:
        intro,_,module=src.partition('\n\n')
        if module.startswith(('import ','from ','def ','class ','@','#')):
            try:ast.parse(module)
            except SyntaxError:return src
            return module
        return src

def suite(driver,maker,sg):
    driver,maker=extract(driver),extract(maker)
    # Move language directives to the beginning of the combined module.
    lines=(driver.strip()+'\n\n'+maker.strip()+'\n').splitlines()
    headers=[l for l in lines if l.startswith('from __future__ import ')]
    return '\n'.join(headers+[l for l in lines if l not in headers])+'\n'+COMMON+(SG if sg else TE)

def digest(s):return hashlib.sha256(s.encode()).hexdigest()

def generate(folder,sg):
    driver=read(folder/'driver/result.json')
    record=read(folder/'conditions.json')
    record['driver_sha256']=digest(driver)
    record['shared']=record['briefs']['mutation']==record['briefs']['z3']
    out={}
    record["extract"]={"driver":driver!=extract(driver)}
    record.update(requests={},syntax={},sha256={},constructor_sha256={})
    for arm in ['direct','mutation','z3']:
        tag='direct' if arm=='direct' else 'mutation'
        name=tag if record['shared'] else arm
        path=folder/'construct'/name/'result.json'
        missing=not path.exists()
        if missing:
            assert Path('.cache/make.log').exists() and str((folder.name,name))[:-1] in Path('.cache/make.log').read_text()
            record.setdefault('no_response',[]).append(arm)
        maker='' if missing else read(path)
        record["extract"][arm]=maker!=extract(maker)
        code='' if missing else suite(driver,maker,sg)
        record['constructor_sha256'][arm]=digest(maker)
        record['sha256'][arm]=digest(code)
        record['requests'][arm]=[]
        for part,num in [(tag,1),(tag,2),('driver',3),('construct/'+name,4)]:
            if num==4 and missing:
                record['requests'][arm].append(dict(hash=None,seconds=300,unreturned=True))
                continue
            r=read(folder/part/f'{num}.json')
            record['requests'][arm].append({k:r[k] for k in ['hash','seconds']})
        try:compile(code,'candidate','exec')
        except SyntaxError as e:record['syntax'][arm]=str(e)
        out[arm]=code
    return out,record

if __name__=='__main__':
    alltests,records={},{}
    for k in Path('sample.txt').read_text().split():
        alltests[k],records[k]=generate(Path('.runs',k),'__' in k)
    for name,d in [('冻结测试-12-22.json',alltests),('输入方案-12-22.json',records),('.cache/locked.json',alltests)]:
        if Path(name).exists():assert read(name)==d
        else:save(name,d)
    print('frozen',len(records),'tasks')
