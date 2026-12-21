"""Check incident evidence from local logs, without loading any generated module."""
import ast,json,hashlib
from pathlib import Path
A=Path(__file__).resolve().parent
D=A.parent/'20261221-205933-BlindCourtV2结构扰动与295题配对'
def load(path):return json.loads(path.read_text())
def body(code,name):
    return next(n for n in ast.parse(code).body if getattr(n,'name','')==name)
def choose(glob):
    root,=list((D/'.runs').glob(glob+'/full'))
    v=load(root/'frozen.json')
    p=load(root.parent/'paired.json')['full']
    for x in ('draft','code'):
        assert load(root.parent/('grade-'+hashlib.sha256(v[x].encode()).hexdigest()+'.json'))==p[x]
    print(root.parent.name, 'strict', p['draft']['strict'],p['code']['strict'],'hit',p['draft']['hit'],p['code']['hit'],'fallback',v['fallback'])
    return root,v,p
root,v,p=choose('0345-000')
n='test_004_info_rejects_none_value'
assert n in p['draft']['f2p'] and n not in p['code']['f2p']
a,b=[body(v[x],n) for x in ('draft','code')]
assert isinstance(a.body[-1],ast.Try) and len(a.body[-1].orelse)==1 and not b.body[-1].orelse
print('removed',ast.unparse(a.body[-1].orelse[0]))
a.body[-1].orelse=[]
assert ast.dump(a)==ast.dump(b)
assert [n,'Unknown','Verified'] in v['edits']
matches=0
for f in root.glob('*.events'):
    res=load(f)
    if res['real']['items'].get(n)!=v['states'][n]['real']:continue
    m=[r['items'][n] for r in res['mutate'] if r['items'].get(n,{}).get('injected')]
    assert len(m)==3 and all(x['error'][0]=='TypeError' and '__init__() should return None' in x['error'][1] for x in m)
    matches+=1
assert matches
print('consistent recordings of the altered function',matches,'each 3/3 constructor errors')
root,v,p=choose('*anti*S37')
row,=v['table']['rows']
assert row['states'][0]['copy_true'] and row['states'][0]['copy_false']
assert 'test_copy_true_view' in v['draft'] and 'test_copy_true_view' not in v['code']
print(row['states'],row['assertions'],v['history'][0]['test_copy_true_view']['label'])
root,v,p=choose('0255-001')
assert 'use_aliases=True' in v['draft'] and 'use_aliases=True' not in v['code']
assert v['history'][0]['test_alias_name_is_replaced']['label']=='Broken-Setup'
print('initial alias flip',p['draft']['f2p'])
root,v,p=choose('*test_plot*S82')
assert v['draft'].replace('def make_label(case):','def make_label():')==v['code']
root,v,p=choose('*presigned*S22')
assert 'def make_successful_try_func(' in load(root/'request4.json')['answer']['python']
assert 'def make_successful_try_func(' not in v['draft'] and 'make_successful_try_func()' in v['draft']
assert not v['edits']
root,v,p=choose('*presigned*S19')
assert v['draft']==v['code']
row,=v['history'][0].values()
assert row['label']=='Verified' and row['mutations']==9
for f in root.glob('*.events'):
    obj=load(f)
    errors=[x['items']['0']['error'][0] for x in obj['mutate'] if x['items'].get('0',{}).get('injected')]
    print('mutation errors',errors)
root,v,p=choose('0878-000')
assert all(j['label']=='Protected-F2P' and j['real']['error']==['SystemExit','0'] for j in v['history'][0].values())
print('exit zero',len(v['history'][0]))
