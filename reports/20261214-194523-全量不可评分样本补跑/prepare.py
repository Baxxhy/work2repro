import sys,json,pathlib,shutil,hashlib,collections,datetime
from pathlib import Path
root=Path(__file__).resolve().parent
old=root.parent/'native-full291-20261214-130824'
orig=Path((old/'output/latest_run.txt').read_text().strip())
model='local_codex_gpt-6-luna'
B=Path('baseline_output')/model
P=Path('proof_results')/model
def read(f):return json.loads(f.read_text())
def table(r):
    return {(i['instance_id'],k):v for i in map(json.loads,(r/'differential/all_results.jsonl').open()) for k,v in i['per_spec'].items()}
def stem(pair):return '_'.join(pair)
def ts():return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
def prepare(folder,keys,stages,n):
    r=root/folder
    r.mkdir()
    m=read(orig/'run_metadata.json')
    (r/B).mkdir(parents=True); (r/P).mkdir(parents=True)
    shutil.copy2(orig/'eval_tasks.jsonl',r/'eval_tasks.jsonl')
    t=r/'subset.tsv'
    t.write_text(''.join(a+'\t'+b+'\n' for a,b in keys))
    m.update(spec_subset=list(keys),spec_subset_path=str(t),output_dir=str(r),stages=stages,n_concurrent=n,start_time=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat())
    m.pop('end_time',None)
    (r/'run_metadata.json').write_text(json.dumps(m,indent=2))
    return r
def reason(pair,i):
    path=orig/B/(stem(pair)+'.json')
    if not path.exists():
        assert pair[0].split('.')[2] in ('testconstraints','test_genai_metrics')
        return 'class_mapping'
    if not i['has_certificate']:
        x=read(path)
        if 'Task state setup failed: git re-init failed' in x['raw_output'][:160]:return 'git_generation'
        assert any(a['error_type']=='invalid_certificate_set' for a in x['llm_errors'])
        return 'no_submission' if (pair[0].split('.')[2],pair[1]) in [('test_fmt','S2'),('test_fmt','S3'),('test_genai_metrics','S6')] else 'no_parsed_submission'
    if i['gold_kind'] is None:return 'missing_replay'
    if 'git re-init failed' in str(i['gold_error'])+str(i['mutant_error']):return 'git_replay'
    if 'failed to apply mask patch' in str(i['mutant_error']):return 'patch_replay'
    if 'failed to remove /testbed/.git' in str(i['gold_error']):return 'git_cleanup_409'
    out=read(orig/P/(stem(pair)+'_gold.json'))['proof_output']
    for pat,code in [('NumPy timedelta','timedelta_value'),("attribute 'fset'",'astropy_fset'),('reindex_columns_na_proxy','pandas_private_api'),('yielded no cases','empty_factory')]:
        if pat in out:return code
    raise ValueError(pair)
def setup():
    pairs=table(orig)
    assert len(pairs)==291
    bad={k:reason(k,i) for k,i in pairs.items() if i['valid_cert'] is None}
    fresh=[k for k,why in bad.items() if not pairs[k]['has_certificate'] or why in ('timedelta_value','astropy_fset','pandas_private_api','empty_factory')]
    keep=[k for k in bad if k not in fresh]
    assert (len(bad),len(fresh),len(keep))==(59,25,34)
    (root/'manifest.json').write_text(json.dumps([dict(instance=k[0],spec=k[1],cause=v,route='generate' if k in fresh else 'replay') for k,v in bad.items()],indent=2))
    print(ts(),collections.Counter(bad.values()))
    prepare('regen',fresh,[2],6)
    r=prepare('replay',keep,[3],6)
    for k in keep:
        f=B/(stem(k)+'.json')
        assert set(read(orig/f)['certificates'])=={k[1]}
        shutil.copy2(orig/f,r/f)
    (root/'audit').mkdir()
    for name in ['native_adapter.py','hide_runtime.py','mask_view.py','run_hidden.py','launch.sh']:
        shutil.copy2(old/name,root/name)
    file=root/'mask_view.py'
    t=file.read_text().replace('            if not possible: raise ValueError', '''            if not possible and name in ("Constraint","EvaluationModel"):
                cls, = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name==name]
                # Keep class and method signatures, withhold initializers and executable bodies.
                class Stub(ast.NodeTransformer):
                    def visit_FunctionDef(self,node):
                        docs = node.body[:1] if ast.get_docstring(node,clean=False) is not None else []
                        node.body = docs+[ast.Raise(exc=ast.Call(func=ast.Name(id="NotImplementedError",ctx=ast.Load()),args=[ast.Constant(value="target implementation withheld")],keywords=[]),cause=None)]
                        return node
                    visit_AsyncFunctionDef=visit_FunctionDef
                    def visit_AnnAssign(self,node):
                        if node.value: node.value=ast.Constant(value=Ellipsis)
                        return node
                    def visit_Assign(self,node):
                        node.value=ast.Constant(value=Ellipsis)
                        return node
                ast.fix_missing_locations(Stub().visit(cls))
                assert cls.col_offset==0 and len(maps)==1
                assert all(isinstance(v,(ast.FunctionDef,ast.AsyncFunctionDef,ast.AnnAssign,ast.Assign,ast.Pass)) or (isinstance(v,ast.Expr) and isinstance(v.value,ast.Constant)) for v in cls.body)
                start=min([cls.lineno]+[e.lineno for e in cls.decorator_list])-1
                lines[start:cls.end_lineno]=[ast.unparse(cls)+"\\n"]
                audit.append(f"{rel}:{name}@{cls.lineno}")
                continue
            if not possible: raise ValueError''')
    file.write_text(t)
    file=root/'run_hidden.py'
    t=file.read_text().replace('from docker.models.containers import ContainerCollection','''from docker.models.containers import ContainerCollection
from featurebench.harness.container import EvalContainerManager
from eval_pipeline import task_state
import docker
old_init=EvalContainerManager.__init__
def init(self,*a,**kw):
    old_init(self,*a,**kw)
    self.client.api.timeout=360
EvalContainerManager.__init__=init
old_cmd=task_state._run_cmd
def cmd(container,command,timeout=60):
    start=time.monotonic()
    rc,out=old_cmd(container,command,timeout=max(300,timeout))
    if "git add -A" in command or not rc:
        logging.info("prepare %s %.2fs ok=%s %s",container.short_id,time.monotonic()-start,rc,command[:55])
    return rc,out
task_state._run_cmd=cmd
from eval_pipeline.adapters import base as base_adapter
original_exec=base_adapter.exec_run_with_timeout
def read_output(container,command,*args,**kw):
    if command=="cat /tmp/eval_output.json":
        kw["timeout"]=90
        ec,content=original_exec(container,command,*args,**kw)
        logging.info("read certificate %s exit=%s size=%s",container.short_id,ec,len(content))
        return ec,content
    return original_exec(container,command,*args,**kw)
base_adapter.exec_run_with_timeout=read_output''').replace('    container=native_run(self,image,*args,**kwargs)','''    fast="featurebench-specs_mlflow-instance_efffa87e" in str(image)
    if fast:
        kwargs["tmpfs"]={"/testbed":"rw,exec,nosuid,nodev,size=5g,mode=0755"}
    container=native_run(self,image,*args,**kwargs)
    if fast:
        # Original setup restores non-hidden files, leaving container dotfiles intact.
        # Restore the identical dotfiles from this pinned image, excluding Git history.
        rc,output=container.exec_run(["bash","-ec",'for f in /root/my_repo/.[!.]*; do if [ "$f" != /root/my_repo/.git ]; then cp -a "$f" /testbed/; fi; done; test -f /testbed/.gitignore'])
        if rc:
            container.remove(force=True)
            raise RuntimeError(output[:240])''')
    file.write_text(t)
    file=root/'launch.sh'
    file.write_text(file.read_text().replace('SPEC_INTERFACE_OUT="$r/output"','SPEC_INTERFACE_OUT="$r/output-$1"').replace('exec .venv/bin/python "$r/run_hidden.py"','folder="$1"; shift\nexec .venv/bin/python "$r/run_hidden.py" --resume "$r/$folder"'))
if __name__=='__main__':setup()
