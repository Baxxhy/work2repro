"""Replay each configured build in a disposable, networkless container for every arm and version."""
import shutil,os,subprocess
from pathlib import Path
from plan import read
import restore_env as env
from restore_env import te

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    te.B=Path(os.environ['B'])
    te.dataset=read(te.B/'data.json')
    env.tests=read('冻结测试-12-22.json')
    env.paths=read('恢复依赖-12-22.json')
    original=te.CONTAINER
    for k,profile in read('build_steps.json').items():
        cache=Path('.cache/restored',k+'.json')
        cache.rename(cache.with_suffix('.before-build'))
        commands="os.chdir('/tmp')\n"
        if profile.get('tool')=='git':
            d=Path('.deps/tools')
            d.mkdir(exist_ok=True)
            for src,name in [('/usr/bin/git','git'),('/lib/x86_64-linux-gnu/libpcre2-8.so.0','libpcre2-8.so.0')]:
                shutil.copy(src,d/name)
            commands+="os.environ['PATH']='/deps/tools:'+os.environ['PATH']\nos.environ['LD_LIBRARY_PATH']='/deps/tools'\n"
        if 'build' in profile:
            commands+="import shutil,subprocess\nshutil.copytree('/workspace','/tmp/project')\n"
            commands+=f"subprocess.run([sys.executable]+{profile['build']!r},cwd='/tmp/project',check=True)\n"
            commands+="sys.path.insert(0,'/tmp/project')\n"
        te.CONTAINER=original.replace("class Recorder:",commands+"class Recorder:")
        env.score(k)
        if profile.get('tool')=='git':
            for name in ('git','libpcre2-8.so.0'):(d/name).unlink()
            d.rmdir()
