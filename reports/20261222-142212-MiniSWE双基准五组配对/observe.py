"""Executed solely inside a disposable, network-disabled task container."""
import ast,os,sys,json,inspect,copy,contextlib,functools,re,traceback
from pathlib import Path
cfg=json.load(open('/tmp/options.json'))
entries=cfg['entries']
seq=[]; checks=[]; case='import'; outcomes={};errors={}; trials=cfg.get('trial') or {}
def snap(x,d=0):
    if type(x) in (int,float,bool,type(None)):return x
    if type(x)==str:return x[:500]
    if d>=3:return {'@type':type(x).__name__}
    try:
        if type(x) in (list,tuple,set,frozenset):
            return [snap(i,d+1) for i in list(x)[:12]]
        if type(x)==dict:return {str(k)[:80]:snap(v,d+1) for k,v in list(x.items())[:16]}
        if type(x).__module__.split('.')[0]=='numpy' and hasattr(x,'size') and x.size<=40:return snap(x.tolist(),d)
        if inspect.isclass(x):return {'@class':x.__name__}
        return {'@type':type(x).__name__,**{k:snap(v,d+1) for k,v in list(vars(x).items())[:10] if not k.startswith('_')}}
    except Exception:return {'@type':type(x).__name__}

def target(fn):
    try:
        f=fn.__func__ if inspect.ismethod(fn) else fn
        if inspect.isclass(f):f=f.__init__
        if not inspect.isfunction(f):return None
        f=inspect.unwrap(f)
        for e in entries:
            path,_,name=e.partition(':')
            if f.__code__.co_filename.endswith('/'+path) and (f.__name__==name.split('.')[-1] or f.__qualname__.endswith(name+'.__init__')):return e
    except Exception:pass
    return None

def invoke(*all_args,**kw):
    site,fn,*a=all_args
    entry=target(fn)
    if not entry:return fn(*a,**kw)
    try:bound=dict(inspect.signature(fn).bind(*a,**kw).arguments)
    except Exception as e:
        errors[case]=type(e).__name__+' during bind';return fn(*a,**kw)
    if inspect.ismethod(fn):bound['@receiver']=fn.__self__
    ix=len(seq)
    row=dict(id=ix,case=case,entry=entry,args=snap(bound),checks=[line for who,line in checks[-1:] if who==case and site==line])
    seq.append(row)
    fail=None;val=None
    try:val=fn(*a,**kw)
    except Exception as e:fail=e
    row['after']=snap(bound)
    row['output']=snap(val) if fail is None else {'@exception':type(fail).__name__,'message':str(fail)[:180]}
    row['identity']=[k for k,v in bound.items() if val is not None and val is v]
    if ix==trials.get('to') and row['args']==trials['args'] and entry==trials['entry'] and case==trials['case']:
        try:
            op=trials['op']
            if op=='raise':
                import builtins
                cls=getattr(builtins,trials['value'])
                if not issubclass(cls,Exception):raise TypeError()
                fail=cls()
            elif op=='identity':
                val=bound[trials['value']];fail=None
            elif op=='attr':
                name=trials['field']
                if name.startswith('_') or name not in vars(val):raise ValueError()
                setattr(val,name,trials['value'])
            elif op=='state':
                arg=bound[trials['field']]
                if type(arg)==list and type(trials['value'])==list:arg[:]=trials['value']
                elif type(arg)==dict and type(trials['value'])==dict:arg.clear();arg.update(trials['value'])
                else:raise ValueError()
            elif op=='return':
                value=trials['value']
                if type(val)==tuple and type(value)==list:value=tuple(value)
                if fail is None and val is not None and type(value)!=type(val) and value is not None:raise TypeError()
                val=value;fail=None
            else:raise ValueError()
            row['injected']=True
        except Exception:row['unsupported']=True
    if fail is not None:raise fail
    return val
def mark(line):
    checks.append([case,line])
    for r in seq:
        if r['case']==case:r['checks'].append(line)
class Transform(ast.NodeTransformer):
    def visit_Call(self,n):
        self.generic_visit(n)
        if isinstance(n.func,ast.Name) and n.func.id in ['super','locals','globals','eval','exec','vars','dir']:return n
        n.args.insert(0,n.func);n.args.insert(0,ast.Constant(n.lineno));n.func=ast.Name('_ms_invoke',ast.Load());return n
    def visit_Assert(self,n):
        self.generic_visit(n)
        return [ast.copy_location(ast.Expr(ast.Call(ast.Name('_ms_mark',ast.Load()),[ast.Constant(n.lineno)],[])),n),n]
def run():
    global case
    filename='/tmp/test_delivery.py'
    tree=Transform().visit(ast.parse(Path(filename).read_text()))
    for_start=0
    for i,n in enumerate(tree.body):
        if isinstance(n,ast.ImportFrom) and n.module=='__future__':for_start=i+1
    tree.body[for_start:for_start]=ast.parse('from __main__ import invoke as _ms_invoke, mark as _ms_mark').body
    src=ast.unparse(ast.fix_missing_locations(tree))
    if cfg['sg']:
        ns={'__name__':'test_delivery'}
        exec(compile(src,filename,'exec'),ns)
        for i,x in enumerate(ns['build_cases']()):
            case=str(i)
            try:ns['check_case'](x);outcomes[case]='pass'
            except BaseException as e:outcomes[case]=type(e).__name__;errors[case]=str(e)[:150]
    else:
        import pytest
        class Watch:
            def pytest_runtest_setup(self,item):
                global case
                case=item.nodeid.partition('::')[-1]
            def pytest_runtest_logreport(self,report):
                k=report.nodeid.partition('::')[-1]
                if report.when=='call' or report.failed:
                    outcomes[k]='pass' if report.passed else 'skipped' if report.skipped else 'failed'
                    if report.failed:
                        errors[k]=str(report.longrepr)[-350:]
                        if 'AssertionError' in errors[k]:outcomes[k]='AssertionError'
                        if 'DID NOT RAISE' in errors[k]:outcomes[k]='Failed'
        path=Path('/tmp/test_observed.py');path.write_text(src)
        pytest.main(['-q','-p','no:cacheprovider','-c','/dev/null',str(path)],plugins=[Watch()])
try:
    with open(os.devnull,'w') as sink,contextlib.redirect_stdout(sink),contextlib.redirect_stderr(sink):run()
except BaseException as e:errors[case]=type(e).__name__+': '+str(e)[:160]
print('RESULT='+json.dumps(dict(calls=seq,outcomes=outcomes,errors=errors,assertions=checks),default=str))
