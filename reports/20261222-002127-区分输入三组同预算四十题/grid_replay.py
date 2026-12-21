"""Post hoc only. Reuse the frozen harness for every point, never feed scores back to a selector."""
import itertools,os,shutil,subprocess,sys
from pathlib import Path
from model import save
from plan import read
from build import suite

def points(r):return list(map(list,itertools.product(*(range(s) for s in r['sizes']))))

if __name__=='__main__':
    path=Path('.grid')
    for d in ['.cache','.scores','.deps']:(path/d).mkdir(parents=True,exist_ok=True)
    for f in ['model.py','remote_score.py','sg_catalog.json','evaluate_te.py','restore_env.py','plan.py',
              'build_dependencies.py','mounts.json','build_steps.json','.deps/six.py']:shutil.copy(f,path/f)
    # No non-target mutants needed for this descriptive diagnostic.
    sg=Path('evaluate_sg.py').read_text()
    assert 'for r in group)' in sg
    (path/'evaluate_sg.py').write_text(sg.replace('for r in group)', 'for r in [selected])'))
    scripts=read('冻结测试-12-22.json')
    batch={}
    for k,r in read('输入方案-12-22.json').items():
        driver=scripts[k]['z3'].split('\n_POINTS=')[0]
        assert suite(driver,r['picks']['z3'],'__' in k)==scripts[k]['z3']
        batch[k]={'grid':suite(driver,points(r),'__' in k)}
    save(path/'.cache/locked.json',batch)
    save(path/'冻结测试-12-22.json',batch)
    with subprocess.Popen([sys.executable,'remote_score.py'],cwd=path) as task:
        for script in ('restore_env.py','build_dependencies.py'):
            subprocess.run([sys.executable,script],cwd=path,check=True)
        assert task.wait()==0
    for k in batch:
        source='.scores' if '__' in k else '.cache/restored'
        assert (path/source/(k+'.json')).is_file()
    print('done',len(batch))
