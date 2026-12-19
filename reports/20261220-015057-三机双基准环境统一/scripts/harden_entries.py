from pathlib import Path
import os,sys,shutil,hashlib,json
base=Path.home()/'Baxxhy/BugReproduce'
dst=base/'bench_preflight/bench_manifest.json'
manifest=json.loads(dst.read_text())
host=manifest['host']
assert host==sys.argv[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_current():
 for rel,old in manifest['files'].items():
  if digest(base/rel)!=old:raise RuntimeError(f'Unrelated drift: {rel}')
check_current()
new={}
for rel,old in manifest['files'].items():
 p=base/rel
 if p.name not in ('bench_guard.py','official_generation_container.py','swtbench_runtime_compat.py','run_evaluation.py'):continue
 s=p.read_text()
 if p.name=='bench_guard.py':
  if 'def check_image(' not in s:s+='\n\n'+Path('strict_guard.py').read_text()
 elif p.name=='official_generation_container.py':
  if 'check_image(container,' not in s:
   a=s.index('def _start_swt_cached(')
   b=s.index('def _start_swt_rebuild(',a)
   c=s.index('def _start_tdd(',b)
   parts=[s[:a],s[a:b],s[b:c],s[c:]]
   for n,ds in [(1,'swt'),(2,'swt'),(3,'tdd')]:
    t=parts[n]
    marker='        assert container is not None\n'
    assert t.count(marker)==1,(p,n)
    k=t.index(marker)+len(marker)
    t=t[:k]+'        from brt6.runtime.bench_guard import check_image\n        check_image(container, "'+ds+'", request["instance_id"])\n'+t[k:]
    if n==1:
     end=t.index('        from brt6.runtime.bench_guard import verify')
     prefix=t[:end]
     start=prefix.find('        from brt6.runtime.offline_dependencies import ensure_cached_dependencies',k)
     if start==-1:start=prefix.index('        if request["instance_id"] in ("django__django-17087"',k)
     t=t[:start]+'''        from brt6.runtime.bench_pinned import ensure_cached_dependencies
        dependency_audit = ensure_cached_dependencies(
            container, repo=request["repo"], instance_id=request["instance_id"], env_name=spec.env_name
        )
'''+t[end:]
    if n==2:
     t=t.replace('        from brt6.runtime.bench_guard import verify','''        from brt6.runtime.bench_pinned import ensure_cached_dependencies
        ensure_cached_dependencies(container, repo=request["repo"], instance_id=request["instance_id"], env_name=spec.env_name)
        from brt6.runtime.bench_guard import verify''')
    parts[n]=t
   s=''.join(parts)
 elif p.name=='swtbench_runtime_compat.py':
  if 'check_image(container,' not in s:
   k=s.index('        def eval_in_container(')
   pos=s.index('            log_dir.mkdir(parents=True, exist_ok=True)\n',k)
   pos=s.index('\n',pos)+1
   end=s.index('            eval_file = log_dir / "eval.sh"',pos)
   section=s[pos:end]
   if section:assert 'runtime_dependency_repair.json' in section,(p,section)
   fingerprint='            _write_container_fingerprint(container, log_dir, isolation)\n' if '_write_container_fingerprint' in section else ''
   s=s[:pos]+fingerprint+'''            from brt6.runtime.bench_guard import check_image
            from brt6.runtime.bench_pinned import ensure_cached_dependencies
            check_image(container, "swt", instance_id)
            dependency_audit = ensure_cached_dependencies(
                container, repo=instance_id.rsplit("-", 1)[0].replace("__", "/", 1), instance_id=instance_id
            )
            (log_dir / "runtime_dependency_repair.json").write_text(
                json.dumps(dependency_audit, indent=2) + "\\n", encoding="utf-8"
            )
'''+s[end:]
 elif p.name=='run_evaluation.py':
  if 'check_image(container,' not in s:
   k=s.index('        from tddbench.harness.bench_pinned import ensure_cached_dependencies')
   s=s[:k]+'''        from tddbench.harness.bench_guard import check_image
        check_image(container, "tdd", instance_id)
'''+s[k:]
 compile(s,str(p),'exec')
 if s!=p.read_text():new[rel]=s
print(host,len(new),'changed',flush=True)
if '--apply' not in sys.argv:sys.exit(0)
backup=Path('guard2_originals')
def put(p,s):
 b=backup/p.relative_to(base)
 b.parent.mkdir(parents=True,exist_ok=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.guard2stage')
 tmp.write_text(s);shutil.copymode(p,tmp);os.replace(tmp,p)
check_current()
for rel,s in sorted(new.items(),key=lambda r:not r[0].endswith('bench_guard.py')):
 put(base/rel,s)
 manifest['files'][rel]=digest(base/rel)
check_current()
if new:put(dst,json.dumps(manifest,sort_keys=True,indent=2))
