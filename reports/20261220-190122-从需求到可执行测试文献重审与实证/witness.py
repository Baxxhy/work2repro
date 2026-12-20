"""Evaluate only the isolated Python assertion over predicted samples, without project imports."""
import json,sys,ast
def decode(y):
 if isinstance(y,list):return list(map(decode,y))
 if isinstance(y,dict):
  if set(y)=={'$tuple'}:return tuple(map(decode,y['$tuple']))
  return {k:decode(v) for k,v in y.items()}
 return y
def verify(src,record):
 t=ast.parse(src)
 allowed={'json','re','datetime','math','decimal','typing','warnings','collections'}
 t.body=[n for n in t.body if (isinstance(n,ast.FunctionDef) and n.name=='accept') or (isinstance(n,ast.Import) and all(a.name in allowed for a in n.names)) or (isinstance(n,ast.ImportFrom) and n.module in allowed)]
 env={}
 try:exec(compile(t,'assertion','exec'),env)
 except Exception as e:return {'unavailable':type(e).__name__}
 out=[]
 for idx,(i,b,y) in enumerate(record['samples']):
  try:
   got=bool(env['accept'](i,decode(y)))
   result='ok' if got==b else 'rejects_allowed' if b else 'accepts_forbidden'
  except BaseException as e:result='unresolved_'+type(e).__name__
  out.append([idx,result])
 return {'sample_zero_based_check':out}
if __name__=='__main__':
 data,notes=json.load(sys.stdin)
 print(json.dumps({k:verify(v['solo_cross'],notes[k]) for k,v in data.items()}))
