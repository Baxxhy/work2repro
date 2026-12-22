from report import *
import ast
def one(a,k):
 p=directory(a,k);v=scores(a,k)['results']['final'];sg=bench(k)=='SG'
 g,b,ok=('gold',k.rsplit('_',1)[1],'pass') if sg else ('head','base','passed')
 raw=cases(k,a,v)
 text=(p/'final.py').read_text()
 ev=list(map(json.loads,(p/'events.jsonl').open()))
 access=[e['inputs'].get('file_path','') for e in ev if e.get('name')=='read_file']
 failed=[]
 for tag in [g,b]+[n for n in v if n not in (g,b) and raw['clean'] and raw['spill']]:
  obj=v[tag];msgs=obj.get('errors') or []
  if isinstance(msgs,dict):msgs=list(msgs.values())
  if obj.get('error'):msgs.append(obj.get('error'))
  for m in msgs[:3]:
   s=str(m).strip().splitlines()
   failed.append(dict(tag=tag,summary=' '.join(s[-4:])[-310:],position=re.findall(r'File "<string>", line (\d+)|test_delivery.py:(\d+):',str(m))[-2:]))
 try:tree=ast.parse(text)
 except SyntaxError:tree=ast.Module(body=[],type_ignores=[])
 observed=[(x.lineno,ast.unparse(x)[:260]) for x in ast.walk(tree) if isinstance(x,ast.Assert) or isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='raises']
 decisions=[read(f)['text'] for f in sorted(p.glob('calls/*/result.json'),key=lambda t:int(t.parent.name)) if read(f)['text']]
 runs=read(Path('.evidence',a,k,'runs.json'))
 return dict(stats=raw,requirement=read(Path('.private/input.json'))[k]['text'],access=access,assertions=observed,source=text,events=failed,decision=decisions,runs=runs,diff=Path('.evidence',a,k,'diff').read_text())
if __name__=='__main__':
 for a in arms:
  z=[one(a,k) for k in keys]
  Path('.evidence',a+'.json').write_text(json.dumps(z,indent=1))
