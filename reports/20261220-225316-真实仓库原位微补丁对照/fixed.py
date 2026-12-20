from mask import *
worker=init+"""
import textwrap,copy
meta=d['patch']['meta']
f=Path(meta['file']);src=f.read_text()
assert '+++ b/'+str(f) in d['mask']
root=ast.parse(src)
scope=next(n for n in root.body if isinstance(n,ast.ClassDef) and n.name==meta['owner']) if meta['owner'] else root
matches=[n for n in scope.body if isinstance(n,ast.FunctionDef) and n.name==meta['target'] and not any('overload' in ast.unparse(v) for v in n.decorator_list)]
assert len(matches)<=1
lines=src.splitlines(keepends=True)
if matches:
 n=matches[0]
 start,end=n.body[0].lineno-1,n.end_lineno
 pre=''.join(lines[:start]);post=''.join(lines[end:]);indent=n.col_offset+4
else:
 at=scope.end_lineno if meta['owner'] else len(lines)
 indent=8 if meta['owner'] else 4
 pre=''.join(lines[:at])+'\\n'+' '*(indent-4)+'def '+meta['target']+'('+meta['args']+'):\\n'
 post=''.join(lines[at:])
out={}
for w,b in d['patch']['bodies'].items():
 code=pre+textwrap.indent(b,' '*indent)+'\\n'+post
 compile(code,str(f),'exec')
 f.write_text(code)
 test=sp.run([sys.executable,'-B','-c',d['runner']],input=json.dumps(d['pool']),text=True,capture_output=True,timeout=150)
 if test.returncode:raise RuntimeError('runner '+str(test.returncode)+' '+test.stderr[-190:])
 result=json.loads(test.stdout)
 out[w]=dict(filehash=hashlib.sha256(code.encode()).hexdigest(),items=result,insert=not matches)
 f.write_text(src)
print(json.dumps(out))
"""
def main():
 mode=sys.argv[1];patch=get('修复候选-12-20.json')
 tests=get('SG_api.json' if mode=='base' else '修订测试-12-20.json')
 runner='worker='+repr(Path('trace_inside.py').read_text())+'\n'+Path('solo.py').read_text()
 def run(k):
  g=k.rsplit('_',1)[0]
  p=dict(mask=masks[g],runner=runner,pool={k:tests[k]},patch=patch[k])
  results=container(p,worker)
  print(json.dumps([k,results]),flush=True)
 with cf.ThreadPoolExecutor(4) as pool:list(pool.map(run,tasks))
if __name__=='__main__':main()
