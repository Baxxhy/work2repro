"""Hold code and actual report inputs fixed in complementary build/fixture comparisons."""
import argparse
import ast
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import tempfile
import tomllib

FIRST={4:(1,'mlck.go'),5:(0,'main.go'),6:(0,'values.go'),7:(0,'verify.go'),
       8:(0,'compare.go'),9:(0,'toml.go'),11:(0,'manifest.go'),12:(0,'lineage.go'),
       13:(0,'writer.go'),14:(0,'merge.go'),15:(0,'drift.go'),16:(0,'report.go'),17:(0,'lineage_helper.go')}
FIELDS=('python_version','seed','deterministic','accuracy')


def sandbox(work,sdk,args):
    cmd=['/usr/bin/bwrap','--unshare-all','--die-with-parent','--ro-bind','/usr','/usr',
         '--ro-bind','/bin','/bin','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64',
         '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(sdk),'/go',
         '--bind',str(work),'/app','--chdir','/app']
    for k,v in {'PATH':'/go/bin:/usr/bin:/bin','HOME':'/tmp','GOROOT':'/go','GOPROXY':'off','GOSUMDB':'off',
                'GOTOOLCHAIN':'local','CGO_ENABLED':'0','GOENV':'off','GOCACHE':'/app/.cache'}.items():
        cmd.extend(('--setenv',k,v))
    return subprocess.run(cmd+args,capture_output=True,text=True,timeout=100,env={})


def check(p):
    assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
    return p.stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get(trace,step,call=0):
    return next(x for x in trace['steps'] if x['step_id']==step)['tool_calls'][call]['arguments']['keystrokes']


def body(text,marker='EOF'):
    return re.search(rf"(?ms)^[^\n]+<<[ ]*'{marker}'\n(.*?)^{marker}$",text)[1]


def apply_python(dir,sdk,text,allowed):
    source=body(text)
    tree=ast.parse(source)
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            assert all(x.name=='re' for x in n.names)
        assert not isinstance(n,ast.ImportFrom)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='open':
            assert ast.literal_eval(n.args[0])==allowed
    f=dir/'step.py'
    f.write_text(source)
    check(sandbox(dir,sdk,['/usr/bin/python3','-I','step.py']))
    f.unlink()


def recover(work,project,steps,sdk):
    tracks=[(steps/f'round-{i}/agent/trajectory.json').read_bytes() for i in range(1,5)]
    r1,r2,r3,r4=map(json.loads,tracks)
    before=work/'round3'
    before.mkdir()
    shutil.copy2(project/'environment/app_init/go.mod',before/'go.mod')
    for step,(call,filename) in FIRST.items():
        (before/filename).write_text(body(get(r1,step,call)))
    (before/'util.go').write_text(body(get(r1,6,1)))
    for s in (50,52):
        cmd=shlex.split(get(r2,s))
        assert cmd[:2]==['sed','-i'] and cmd[-1]=='/app/toml.go'
        check(sandbox(before,sdk,['/usr/bin/sed',*cmd[1:]]))
    with (before/'toml.go').open('a') as f:
        for s in (55,56):
            cmd=shlex.split(get(r2,s))
            assert cmd[0]=='printf' and cmd[2:]==['>>','/app/toml.go']
            f.write(check(sandbox(before,sdk,['/usr/bin/printf',cmd[1]])))
    for s,target in ((21,'drift.go'),(22,'report.go')):
        apply_python(before,sdk,get(r3,s),target)
    after=work/'round4'
    shutil.copytree(before,after,ignore=shutil.ignore_patterns('.cache'))
    (after/'compare.go').write_text(body(get(r4,8)))
    cmd=shlex.split(get(r4,12))
    assert cmd[:2]==['sed','-i'] and cmd[-1]=='report.go'
    check(sandbox(after,sdk,['/usr/bin/sed',*cmd[1:]]))
    hashes={d.name:{f.name:sha(f.read_bytes()) for f in sorted(d.glob('*.go'))} for d in (before,after)}
    for d in (before,after):
        check(sandbox(work,sdk,['/bin/sh','-c',f'cd {d.name} && /go/bin/go build -o repro-verify .']))
    return hashes,[sha(raw) for raw in tracks]


def inputs(project):
    files=[(project/f'steps/round-{i}/tests/test.sh').read_text() for i in (3,4)]
    manifests=[body(next(x for x in t.split('cat > /tmp/testdata/') if x.startswith('lineage_test_manifest.toml')),
                    'TOMLEOF') for t in files]
    lineages=[body(next(x for x in t.split('cat > /tmp/testdata/') if x.startswith('lineage_valid.json')),
                   'LINEAGEEOF') for t in files]
    assert lineages[0]==lineages[1]
    assert [len(tomllib.loads(m)['outputs']['metrics']) for m in manifests]==[1,1]
    return manifests,lineages[0]


def checkpoint(dims=None):
    # Recreate the two ordinary float32 tensors in the verifier's valid fixture.
    meta=json.dumps({'name':'test-model-v1','framework':'pytorch','seed':42,'timestamp':'2024-01-15T10:30:00Z'}).encode()
    data=b'MLCK'+struct.pack('<III',1,2,len(meta))+meta
    for name,shape,values in [('layer1.weight',dims or [3,4],[i*.1 for i in range(12)]),
                               ('layer2.bias',[2,3],[i*.5 for i in range(6)])]:
        label=name.encode()
        data+=struct.pack('<I',len(label))+label+struct.pack('<BI',0,len(shape))
        data+=struct.pack('<'+'I'*len(shape),*shape)
        data+=struct.pack('<'+'f'*len(values),*values)
    return data+hashlib.sha256(data).digest()


def report(dir,sdk,manifest):
    (dir/'manifest.toml').write_text(manifest)
    p=sandbox(dir,sdk,['./repro-verify','generate-report','manifest.toml','--checkpoint','valid.bin','--lineage','lineage.json'])
    output=json.loads(p.stdout)
    output.pop('timestamp',None)
    return dict(exit=p.returncode, report=output, stderr=p.stderr)


def execute(work,sdk,manifests,lineage):
    official3,official4=manifests
    variants=[]
    for mask in product([False,True],repeat=len(FIELDS)):
        text=official3
        for field,new_value in zip(FIELDS,mask,strict=True):
            if not new_value:
                continue
            pat=rf'(?m)^{field} = .*$'
            value=re.search(pat,official4)[0]
            text,n=re.subn(pat,lambda _m:value,text)
            assert n==1
        if all(mask):
            assert text==official4
        variants.append((text,mask))
    rows,controls=[],[]
    for stage in ('round3','round4'):
        for trial in range(1,4):
            with tempfile.TemporaryDirectory() as d:
                target=Path(d)
                shutil.copy2(work/stage/'repro-verify',target/'repro-verify')
                (target/'valid.bin').write_bytes(checkpoint())
                (target/'different_shape.bin').write_bytes(checkpoint([4,3]))
                (target/'lineage.json').write_text(lineage)
                for manifest,mask in variants:
                    observation=report(target,sdk,manifest)
                    rows.append(dict(stage=stage,repeat=trial,changed=[k for k,v in zip(FIELDS,mask) if v],**observation))
                if stage=='round4':
                    for test,pair in [('mismatch','different_shape.bin'),('same','valid.bin')]:
                        p=sandbox(target,sdk,['./repro-verify','compare-outputs','valid.bin',pair,'--histogram'])
                        controls.append(dict(stage=stage,repeat=trial,test=test,exit=p.returncode,report=json.loads(p.stdout)))
    return rows,controls


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('project','steps','sdk','output'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    project,sdk=a.project.resolve(),a.sdk.resolve()
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        code,tracks=recover(work,project,a.steps.resolve(),sdk)
        manifests,lineage=inputs(project)
        rows,controls=execute(work,sdk,manifests,lineage)
    record=dict(source_sha256=code,traces_sha256=tracks,manifests=manifests,lineage=lineage,
                checkpoint_sha256=sha(checkpoint()),rows=rows,additions=controls)
    a.output.write_text(json.dumps(record,indent=2)+'\n')
