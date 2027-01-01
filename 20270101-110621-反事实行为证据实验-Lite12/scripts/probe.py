import json,inspect,traceback
def short(x):
 try:return repr(x)[:250]
 except Exception:return '<unprintable>'
ns={}
exec(draft,ns)
real=ns['target']
sub={'real':real}
exec(candidate,sub)
events=[]
def call(*a,**kw):
 e={'in':short((a,kw))}
 events.append(e)
 try:
  result=sub.get('substitute',real)(*a,**kw)
  e['out']=short(result)
  return result
 except Exception as ex:
  e['exception']=short(ex)
  raise
 finally:
  if a and hasattr(a[0],'__dict__'):e['state']=short(vars(a[0]))
ns['target']=call
rows=[]
for i,case in enumerate(ns['build_cases']()):
 events=[]
 row={'i':i,'calls':events,'status':'pass'}
 try:ns['check_case'](case)
 except Exception as ex:
  row.update(status='reject' if isinstance(ex,AssertionError) else 'error',detail=traceback.format_exc()[-500:])
 rows.append(row)
print('CFRESULT'+json.dumps(dict(source=inspect.getsource(real),entry=real.__module__+'.'+real.__qualname__,rows=rows)))
