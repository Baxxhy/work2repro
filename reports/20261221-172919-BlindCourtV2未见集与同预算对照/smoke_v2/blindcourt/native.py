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

def run(d):
    out={};errors=[];tr={};suite=d['code'];mode=d.get('mode','real')
    def reset():
        tr.clear();tr.update(calls=0,binding=0,injected=0,checked=0,invalid=False,entered=0)
    reset()
    def wrap(fn,index):
        try:sig=inspect.signature(fn)
        except (ValueError,TypeError):sig=None
        def call(*args,**kw):
            if tr.get('inside'):
                tr['invalid']=True
                raise RuntimeError('recursive challenge')
            tr['calls']+=1
            if sig is not None:
                try:sig.bind(*args,**kw)
                except TypeError:
                    tr['binding']+=1
                    raise
            tr['entered']+=1
            probe=d.get('probe',{})
            selected=mode!='real' and index==probe.get('entry',0)
            if d.get('pure') and not selected:
                tr['invalid']=True
                raise RuntimeError('unprobed invocation')
            if not selected:return fn(*args,**kw)
            space={}
            try:
                exec(probe['source'],space)
                if not space['applies'](*args,**kw):
                    if d.get('pure'):raise ValueError('no match')
                    return fn(*args,**kw)
            except BaseException:
                tr['invalid']=True
                raise
            tr['injected']+=1
            tr['inside']=mode!='observe'
            result=exc=None
            try:
                if mode=='observe':result=fn(*args,**kw)
                else:result=space[mode](*args,**kw)
            except BaseException as e:exc=e
            try:
                vals=space['observe'](result,exc,args,kw)
                if not isinstance(vals,dict) or not all(type(v)==bool for v in vals.values()):raise ValueError()
                tr.setdefault('observed',[]).append(vals)
                if mode!='observe' and (vals!=probe[mode] or (exc is not None and type(exc).__name__ not in probe.get('exceptions',[]))):
                    tr['invalid']=True
                else:tr['checked']+=1
            except BaseException:tr['invalid']=True
            tr['inside']=False
            if exc is not None:raise exc
            return result
        return call
    def save(name,status,e=None):
        out[name]=dict(status=status,error=error(e) if e is not None else [],**tr)
    if d.get('sg'):
        ns={'__name__':'certificate'}
        exec(suite,ns)
        fn=ns['target']
        if d.get('monitor'):ns['target']=wrap(fn,0)
        for i,case in enumerate(ns['build_cases']()):
            reset()
            try:ns['check_case'](case)
            except BaseException as e:save(str(i),'reject' if isinstance(e,AssertionError) else 'error',e)
            else:save(str(i),'pass')
    else:
        import importlib as loader
        framework=loader.import_module(d['runner'])
        if d.get('monitor'):
            for index,entry in enumerate(d['entries']):
                if mode!='real' and not d.get('pure') and index!=d['probe'].get('entry',0):continue
                try:
                    obj,key,raw=locate(entry)
                    if isinstance(raw,(staticmethod,classmethod)):new=type(raw)(wrap(raw.__func__,index))
                    elif isinstance(raw,property):new=property(wrap(raw.fget,index),raw.fset,raw.fdel)
                    elif inspect.isclass(raw):
                        obj,key=raw,'__init__'
                        new=wrap(raw.__init__,index)
                    else:new=wrap(raw,index)
                    setattr(obj,key,new)
                except (LookupError,AttributeError,TypeError,ImportError) as e:
                    if d.get('pure'):raise
                    errors.append(error(e))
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
