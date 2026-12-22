"""Run only in the benchmark sandbox. A verdict is a hypothesis, not gold."""
import sys,inspect,json,ast,copy,os,traceback
from pathlib import Path
def short(x):
    try:return repr(x)[:260]
    except Exception:return '?'
def same(x,y):
    return x is y or type(x)==type(y) and short(x)==short(y)
def judge(a,k,y):
    try:
        v=law.verdict(*copy.deepcopy((a,k,y)))
        if type(v) is bool:return v
    except Exception:pass
    return None
def run():
    global law
    import law
    mode=sys.argv[1]
    quote=getattr(law,'quote','')
    anchored=bool(quote and ' '.join(quote.split()) in ' '.join(Path('/tmp/requirement.txt').read_text().split()))
    sub=law.subject
    bare=lambda f:getattr(f,'__func__',f)
    pool=[]
    rows=[]
    for point in law.points():
        if len(point)==3:name,a,y=point;k={}
        else:name,a,k,y=point
        r=dict(name=str(name),args=short((a,k)),prediction=short(y))
        rows.append(r)
        try:
            inspect.signature(sub).bind(*a,**k)
            r['supported']=judge(a,k,y)
            if r['supported'] is True:pool.append((str(name),a,k,y))
            if mode=='plan':
                aa,kk=copy.deepcopy((a,k))
                try:o=sub(*aa,**kk)
                except Exception as e:o=e
                r.update(observed=short(o),accepted=judge(a,k,o))
        except Exception as e:r['error']=short(e)
    if mode=='plan':
        return dict(anchored=anchored,quote=quote,points=rows,matrix=[[judge(a,k,y) for _,_,_,y in pool] for _,a,k,_ in pool],labels=[t[0] for t in pool])
    import bridge
    calls=[]
    desired=os.environ.get('SELECT','')
    def wrap(fn,*args,**kw):
        if bare(fn) is not bare(sub):return fn(*args,**kw)
        receiver=getattr(fn,'__self__',None)
        a=(receiver,)+args if receiver is not None and getattr(sub,'__self__',None) is None else args
        item=bridge.current
        row=dict(item=item,at=len(calls),input=short((a,kw)))
        calls.append(row)
        try:aa,kk=copy.deepcopy((a,kw))
        except Exception:return fn(*args,**kw)
        try:real=fn(*args,**kw)
        except Exception as e:real=e
        row.update(real=short(real),allowed=judge(aa,kk,real))
        candidates=[(n,y) for n,_,_,y in pool]
        try:candidates.extend(('alternative',y) for y in law.alternatives(*copy.deepcopy((aa,kk,real))))
        except Exception:pass
        for j,(n,y) in enumerate(candidates):
            if same(real,y):continue
            v=judge(aa,kk,y)
            if v is None:continue
            side='good' if v else 'bad'
            if side in row:continue
            row[side]=dict(source=n,value=short(y))
            if item and desired==str(row['at'])+side:
                z=copy.deepcopy(y)
                row['injected']=side
                if isinstance(z,BaseException):raise z
                return z
        if isinstance(real,BaseException):raise real
        return real
    class Patch(ast.NodeTransformer):
        def visit_Call(self,node):
            self.generic_visit(node)
            if isinstance(node.func,(ast.Attribute,ast.Name)) and getattr(node.func,'id','') not in ('super','locals','vars','globals','eval','exec','dir'):
                node.args.insert(0,node.func)
                node.func=ast.Name(id='__contrast_call__',ctx=ast.Load())
            return node
    src=ast.parse(Path('/tmp/test_delivery.py').read_text())
    Path('/tmp/test_replay.py').write_text(ast.unparse(ast.fix_missing_locations(Patch().visit(src))))
    import builtins
    builtins.__contrast_call__=wrap
    return dict(anchored=anchored,quote=quote,status=bridge.run(),calls=calls)
if __name__=='__main__':
    try:data=run()
    except Exception as e:data=dict(reason=short(e),trace=traceback.format_exc()[-500:])
    print('EVIDENCE='+json.dumps(data))
