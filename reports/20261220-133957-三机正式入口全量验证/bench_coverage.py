"""Supply offline tools required by official TDD before running either patch state."""
import io,tarfile,json,hashlib
from pathlib import Path

def ensure_coverage(container, repo):
    py = '/opt/miniconda3/envs/testbed/bin/python'
    base = Path(__file__).parent
    lock = json.loads((base/'coverage_lock.json').read_text())
    rc,out = container.exec_run([py,'-c','import sys; print(sys.version_info[1])'])
    if rc: raise RuntimeError('Cannot inspect testbed Python')
    minor = out.strip().decode()
    modules = [('coverage',minor)]
    if repo == 'sphinx-doc/sphinx':
        modules.append(('pytest_cov','4.1.0' if int(minor)>=7 else '2.12.1'))
    results={}
    for name,key in modules:
        check = [py,'-c','import '+name+' as module; print(getattr(module,"__version__","present"))']
        rc,out = container.exec_run(check)
        if rc:
            filename,digest = lock[key]
            wheel = base/'coverage_wheels'/filename
            if hashlib.sha256(wheel.read_bytes()).hexdigest()!=digest: raise RuntimeError('Wheel mismatch '+filename)
            buf=io.BytesIO()
            with tarfile.open(fileobj=buf,mode='w') as tar: tar.add(wheel,arcname=filename)
            if not container.put_archive('/tmp',buf.getvalue()): raise RuntimeError('Could not stage '+filename)
            rc,out=container.exec_run([py,'-m','pip','install','--no-index','--no-deps','--disable-pip-version-check','/tmp/'+filename])
            if rc:raise RuntimeError('Offline installation failed '+filename+': '+repr(out[-500:]))
            rc,out=container.exec_run(check)
            if rc:raise RuntimeError('Import failed after installation: '+repr(out[-500:]))
            results[name]='installed '+filename
        else:
            results[name]='present '+out.strip().decode(errors='replace')[-80:]
    rc,out=container.exec_run(['/opt/miniconda3/envs/testbed/bin/coverage','--version'])
    if rc:raise RuntimeError('Missing coverage executable: '+repr(out[-400:]))
    return results
