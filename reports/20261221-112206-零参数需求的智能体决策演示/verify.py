from pathlib import Path
import ast, re, json
root=Path(__file__).resolve().parent.parent
task='0339-008'
raw=next(root.glob('20261221-014145-*/.work/'+task))
replay=next(root.glob('20261221-092516-*/.replay/'+task+'.draft.json'))
def read(file):
    return json.loads(file.read_text())
a=read(raw/'review.json')
r=read(replay)
d=read(raw/'draft.json')['code']
f=read(raw/'evaluation.json')
u=a['partition']['undefined_domains'][0]
keys=[w for w in re.findall('[a-zA-Z0-9_]+',u['condition'].lower()) if len(w)>=4 and w not in {'input','value','when','with','that','from','into'}]
print(task,'候选词',keys,'门槛',max(1,len(keys)//2))
print('原稿测试名 | 旧版 | 修复版 | 文字匹配 | 最终保留')
for fn in ast.parse(d).body:
    if not isinstance(fn,ast.FunctionDef):continue
    name=fn.name
    matches=[w for w in keys if w in (ast.dump(fn)+' '+name).lower()]
    result=[r[v]['final']['items'][name] for v in ('base','head')]
    kept=name in f['base']['final']['items']
    assert kept==(name in f['head']['final']['items'])
    print(name,*result,matches,kept,sep=' | ')
    if name=='test_no_arrays_raises_assertion_error':
        assert matches==['array'] and not kept
        assert 'DID NOT RAISE' in result[0][1] and result[1]==['pass']
        assert any(x['test_name']==name and 'U1' in x['detail'] for x in a['causal_findings'])
        print(ast.get_source_segment(d,fn))
