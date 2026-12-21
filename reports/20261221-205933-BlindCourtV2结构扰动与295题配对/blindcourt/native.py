"""Container-only runner. Never execute a generated module on the host."""
import contextlib,importlib,inspect,json,os,sys,tempfile
from pathlib import Path

def error(e):
    msg=str(e).splitlines()
    return [type(e).__name__,msg[0][:200] if msg and not isinstance(e,SyntaxError) else '']

def locate(entry):
    f,_,qual=entry.partition(':')
    parts=list(Path(f).with_suffix('').parts)
    if parts[-1]=='__init__':parts.pop()
    for i in range(len(parts)):
        try:
            parent=importlib.import_module('.'.join(parts[i:]))
            if Path(parent.__file__).resolve()!=Path(f).resolve():continue
            for attr in qual.split('.')[:-1]:parent=getattr(parent,attr)
            name=qual.split('.')[-1]
            raw=inspect.getattr_static(parent,name)
            return parent,name,raw
        except (ImportError,AttributeError,TypeError):continue
    raise LookupError(entry)

def variations(value,inputs,masked):
    if masked:
        yield from (None,False,True,0,'',[],{},(None,None))
    else:
        if type(value)==bool:yield not value
        elif isinstance(value,(int,float,complex)):
            yield value+1
            if value!=0:yield 0
        elif isinstance(value,(str,list,tuple,bytes)) and len(value):
            yield value[:0]
            if len(value)>1:yield value[:-1]
        elif isinstance(value,(set,dict)) and len(value):
            yield type(value)()
            v=value.copy()
            if isinstance(v,set):v.pop()
            else:v.pop(next(iter(v)))
            if v:yield v
        elif hasattr(value,'iloc'):yield value.iloc[:0].copy()
        elif hasattr(value,'shape') and getattr(value,'ndim',0):yield value[:0].copy()
        elif hasattr(value,'__dict__'):
            import copy
            for k,v in vars(value).items():
                if k.startswith('_') or type(v) not in (bool,str,float,int):continue
                try:
                    out=copy.copy(value)
                    if out is value:continue
                    setattr(out,k,not v if type(v)==bool else '' if type(v)==str else v+1)
                    yield out
                except Exception:continue
        if value is not None:yield None
    for v in inputs:
        if masked or v is not value:yield v

def observer(source):
    if not source:return None
    import ast
    allowed={'len','isinstance','bool','all','any','abs','min','max','str','int','float','tuple','list','dict','set','hasattr','getattr','sum','type','Exception','ValueError','TypeError','AssertionError'}
    try:
        f=compile(source,'<observe>','exec',ast.PyCF_ONLY_AST).body[0]
        if not isinstance(f,ast.FunctionDef) or f.decorator_list or f.args.defaults or f.args.kwonlyargs or f.returns or any(a.annotation for a in f.args.args):return None
        for n in ast.walk(f):
            if isinstance(n,(ast.Import,ast.ImportFrom,ast.Delete,ast.AugAssign,ast.With,ast.Global,ast.Nonlocal,ast.Raise,ast.While,ast.For,ast.NamedExpr)):return None
            if isinstance(n,ast.Assign) and any(not isinstance(t,ast.Name) for t in n.targets):return None
            if isinstance(n,ast.Attribute) and (n.attr.startswith('__') or not isinstance(n.ctx,ast.Load)):return None
            if isinstance(n,ast.Subscript) and not isinstance(n.ctx,ast.Load):return None
            if isinstance(n,ast.Call) and (not isinstance(n.func,ast.Name) or n.func.id not in allowed):return None
        import builtins
        space={'__builtins__':{k:getattr(builtins,k) for k in allowed}}
        exec(ast.unparse(f),space)
        return space.get('observe_q')
    except Exception:return None

def run(d):
    out={};errors=[];tr={};suite=d['code'];idx=d.get('mutation')
    masked=d.get('sg') or d.get('pure')
    observe=observer(d.get('observer'))
    def reset():
        tr.clear();tr.update(calls=0,binding=0,injected=0,entered=0,width=0)
    reset()
    def wrap(fn,index,outer=False):
        try:sig=inspect.signature(fn)
        except (ValueError,TypeError):sig=None
        def call(*args,**kw):
            if tr.get('inside'):return fn(*args,**kw)
            tr['calls']+=1
            if sig is not None:
                try:sig.bind(*args,**kw)
                except TypeError:
                    tr['binding']+=1
                    raise
            if outer:
                tr['outer']=tr.get('outer',0)+1
                return fn(*args,**kw)
            tr['entered']+=1
            tr['inside']=True
            try:
                if masked and idx is not None:result=None
                elif d.get('pure'):raise NotImplementedError('withheld')
                else:
                    try:result=fn(*args,**kw)
                    except BaseException as exc:
                        tr['internal']=type(exc).__name__
                        raise
                if observe and idx is None:
                    try:
                        vals=observe(result,None,args,kw)
                        if type(vals)==dict and all(type(a)==str and type(b)==bool for a,b in vals.items()):
                            tr.setdefault('observed',[]).append(vals)
                    except BaseException:pass
                if idx is not None:
                    try:vs=list(variations(result,(*args,*kw.values()),masked))
                    except Exception:vs=[]
                    tr['width']=max(len(vs),tr['width'])
                    if idx<len(vs):
                        tr['injected']+=1
                        return vs[idx]
                return result
            finally:tr['inside']=False
        call._instrumented=True
        return call
    def save(name,status,e=None):
        out[name]=dict(status=status,error=error(e) if e is not None else [],**tr)
    installed=0
    if d.get('monitor'):
        for index,entry in enumerate(d.get('entries',[])):
            try:
                obj,key,raw=locate(entry)
                if isinstance(raw,(staticmethod,classmethod)):new=type(raw)(wrap(raw.__func__,index))
                elif isinstance(raw,property):new=property(wrap(raw.fget,index),raw.fset,raw.fdel)
                elif inspect.isclass(raw):
                    if raw.__init__ is object.__init__:
                        obj,key=raw,'__new__'
                        new=staticmethod(wrap(raw.__new__,index))
                    else:
                        obj,key=raw,'__init__'
                        new=wrap(raw.__init__,index)
                else:new=wrap(raw,index)
                setattr(obj,key,new)
                installed+=1
            except (LookupError,AttributeError,TypeError,ImportError):
                if d.get('pure') and not d.get('sg'):raise
    if d.get('sg'):
        ns={'__name__':'certificate'}
        exec(suite,ns)
        prep={'import':tr.copy()}
        reset()
        fn=ns['target']
        if d.get('monitor') and not getattr(fn,'_instrumented',False):
            ns['target']=wrap(fn,0,outer=installed>0)
        batch=list(ns['build_cases']())
        prep['build']=tr.copy()
        for i,case in enumerate(batch):
            reset()
            try:
                if set(case)!={'args','kwargs'}:raise ValueError('case schema')
                ns['check_case'](case)
            except BaseException as e:save(str(i),'reject' if isinstance(e,AssertionError) else 'error',e)
            else:save(str(i),'pass')
        return dict(items=out,collection=errors,preparation=prep)
    else:
        import importlib as loader
        framework=loader.import_module(d['runner'])
        class Events:
            def runtest_setup(self,item):reset()
            def runtest_makereport(self,item,call):
                name=item.nodeid.partition('::')[2]
                if call.excinfo:
                    e=call.excinfo.value
                    st='error' if call.when!='call' else 'reject' if isinstance(e,(AssertionError,framework.fail.Exception)) else 'fail'
                    if isinstance(e,framework.skip.Exception):st='skip'
                    save(name,st,e)
                elif call.when=='call':save(name,'pass')
            def exception_interact(self,node,call,report):
                if call.when=='collect' and call.excinfo:errors.append(error(call.excinfo.value))
        for hook in ('runtest_setup','runtest_makereport','exception_interact'):
            setattr(Events,d['runner']+'_'+hook,getattr(Events,hook))
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'test_generated.py'
            f.write_text(suite)
            rc=framework.main(['-q','--tb=no','--assert=plain','-c','/dev/null','-p','no:cacheprovider',str(f)],plugins=[Events()])
            if rc>1:errors.append(['CollectionError',str(int(rc))])
    return dict(items=out,collection=errors[:3])

if __name__=='__main__':
    with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
        try:payload=run(json.load(sys.stdin))
        except BaseException as e:payload=dict(items={},collection=[error(e)])
    print(json.dumps(payload))
