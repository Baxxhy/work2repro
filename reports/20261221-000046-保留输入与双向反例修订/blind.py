from rewrite import *
def hide(r):
 src=r['code'];a=src.splitlines();items={}
 for n in ast.walk(ast.parse(src)):
  if isinstance(n,ast.Assert):
   t=n.test;o=t
   if isinstance(t,ast.Compare):
    o=t.left
    if isinstance(o,ast.Constant) and len(t.comparators)==1:o=t.comparators[0]
   if isinstance(o,ast.UnaryOp):o=o.operand
   if isinstance(o,(ast.Name,ast.Call,ast.Attribute,ast.Subscript)):items[n.lineno]=ast.unparse(o)
   for i in range(n.lineno-1,n.end_lineno):a[i]=''
   a[n.lineno-1]='  OBSERVE '+items.get(n.lineno,'(omitted)')
  elif isinstance(n,ast.With) and 'raises(' in ast.unparse(n.items[0].context_expr):a[n.lineno-1]='  OBSERVE exception type (omitted)'
 return dict(requirement=r['text'],input_context='\n'.join(a),observable_by_original_line=items)
askblind="""Predict required properties from the exact documentation and concrete input context only. Original checks are hidden. Do not infer requirements from the test names. For each OBSERVE, consider the weakest necessary predicate that rejects definite violations. Avoid guessing exact values, formats, order, length or implementation details when only a weaker constraint follows. Use y to represent the value of the entire provided observable expression. Include no other variables. Up to 12 lines. Return JSON only {"review":"brief account of what is and is not specified","explore":[],"models":[{"line":15,"quote":"continuous exact quote (6-200 chars) from requirement","when":"reason condition is reached","vars":{"y":"exact expression from observable_by_original_line"},"sorts":{"y":"str"},"req":"len(y) > 0"}]}. Allowed sorts are str, real, int, bool, strings (list[str]), setstr (set[str]). Allowed formulas are Python expressions on y and literals using ==, !=, <, >, <=, >=, len, in/not in, .startswith, .endswith, and/or/not. Skip unsupported expressions, conditions that cannot be inferred, and completely unspecified cases. Never require a specific order if only contents are mandated."""
def oneblind(k):
 r=db[k];a=call(k,'hidden',askblind,hide(r))
 c=solveall(k,r,a);folder=P('.calls')/k;dump(folder/'hidden_alignment.json',c)
 print('hidden',k,len(c['feedback']),flush=True)
 if c['feedback']:
  d=body(k,r,True);d['audit']=a
  call(k,'BlindList',task,d)
  d['counterexamples']=c['feedback']
  call(k,'BlindFormal',task,d)
if __name__=='__main__':
 keys=[k for k in db if ('__' in k)==(sys.argv[1]=='SG')]
 with cf.ThreadPoolExecutor(3) as ex:list(ex.map(oneblind,keys))
