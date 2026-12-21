"""Post hoc environment sensitivity for missing native libraries. All arms, both versions."""
import os,re,subprocess,tempfile,json,shutil
from pathlib import Path
from plan import read,save
from restore_env import install_metadata
import evaluate_te as te
if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    te.B=Path(os.environ['B'])
    te.dataset=read(te.B/'data.json')
    files=read('冻结测试-12-22.json')
    paths=read('恢复依赖-12-22.json')
    results={}
    for k,libs in paths.items():
        data=Path('.cache/restored',k+'.json').read_text()
        names=set(re.findall(r'([A-Za-z0-9_.+-]+\.so(?:\.\d+)*): cannot open shared object file',data))
        if not names:continue
        base=Path('/root/lby-docker/tex-repair')
        extra=sorted({str(f.parent) for name in names for f in base.glob('*/usr/lib/x86_64-linux-gnu/'+name)
                      if f.is_file() and f.resolve().is_relative_to(base)})
        print(k,sorted(names),extra,flush=True)
        if not extra:continue
        library_path=':'.join('/libraries/'+str(len(libs)+j) for j in range(len(extra)))
        base_env=te.os.environ
        # Configure the dynamic loader before the container Python process starts.
        te.CONTAINER=te.CONTAINER.replace('class Recorder:',"os.chdir('/tmp')\nclass Recorder:")
        command=te.subprocess.run
        def run(args,*a,**kw):
            if args[:2]==['docker','run']:
                args=args[:2]+['-e','LD_LIBRARY_PATH='+library_path]+args[2:]
            return command(args,*a,**kw)
        te.subprocess.run=run
        output={a:{} for a in files[k]}
        with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as td:
            for ver,repo in te.commands(k,Path(td)):
                if ver=='base':install_metadata(repo)
                known={}
                for a,code in files[k].items():
                    if code not in known:known[code]=te.run(repo,code,libs+extra)
                    output[a][ver]=known[code]
        te.subprocess.run=command
        results[k]=output
        for arm,row in output.items():print(arm,row['base']['tests'],row['head']['tests'])
    save('动态库补验-12-22.json',results)
