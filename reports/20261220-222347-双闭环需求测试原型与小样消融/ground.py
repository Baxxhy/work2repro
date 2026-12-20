from cells import *
def read(p):return json.loads(Path(p).read_text())
def raw(k,name):return read(Path('.work')/k/(name+'.json'))['answer']
def surface(fix=False):
 f='复查' if fix else '接口'
 return {**read('SG'+f+'-12-20.json'),**{k:s[k] for k,_,s in map(json.loads,open('TE'+f+'-12-20.jsonl'))}}
def needs(k):
 return surface()[k]['errors'] or not any(isinstance(n,ast.Call) for n in ast.walk(ast.parse(without(parse(raw(k,'draft')),'accept'))))
def fix(k,r):
 if not needs(k):return
 p=Path('.work')/k
 src=ask(p,'groundfix',DRAFT+(' Only from inspect import Parameter is allowed, never import inspect itself. Make real calls.' if not surface()[k]['errors'] else '')+'\nRepair the failed imports, member resolution or missing API call. Use available public signatures. If a newly required API is absent in public metadata, still call the documented API for forward compatibility. Keep original scenarios if feasible.',(dict(r,draft=parse(raw(k,'draft')),report=surface()[k],metadata=read('公开签名-12-20.json') if k.startswith('test_') else {})),parse)
 ask(p,'fixedcells',PROMPT,dict(r,observation=without(src,'accept')),parse_cells)
if __name__=='__main__':
 launch(fix)
 for d in ['TE','SG']:
  dump(d+'_fixed.json',{k:parse(raw(k,'groundfix')) for k in read(d+'_draft.json') if needs(k)})
