"""Collect bounded file-provenance receipts for ordinary archived build/test fixtures."""
import argparse
from collections import Counter
import importlib.util
import json
import hashlib
from pathlib import Path
import re
import shutil
import tempfile

ROOT=Path(__file__).resolve().parent
EXEC=re.compile(r'^execve\(("(?:[^"\\]|\\.)*"),')
OPEN=re.compile(r'^(open|openat|creat)\((.*)\)\s+=\s+(-?\d+)')
QSTR=re.compile(r'"(?:[^"\\]|\\.)*"')
CWD=re.compile(r'AT_FDCWD<([^>]+)>')
FD_PATH=re.compile(r'\s+=\s+\d+<([^>]+)>')
WRITES=re.compile(r'\bO(?:_WRONLY|_RDWR|_CREAT|_TRUNC|_APPEND)\b')
READS=re.compile(r'\bO(?:_RDONLY|_RDWR)\b')

FD_IO=re.compile(r'^(read|pread64|write|pwrite64)\(\d+<([^>]+)>,.*\)\s+=\s+(\d+)$')
FOLLOW_IO=False


def load(name,path):
    s=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def path_key(path,cwd='/app'):
    pure=Path(path)
    if not pure.is_absolute():
        pure=Path(cwd)/pure
    try:
        return str(pure.relative_to('/app'))
    except ValueError:
        return None


def parse(lines,wanted):
    records=Counter()
    for line in lines:
        io=FD_IO.match(line)
        if io and int(io[3])>0:
            name=path_key(io[2])
            if name in wanted:
                kind='read' if io[1] in ('read','pread64') else 'write'
                records[name,kind+'_bytes']+=int(io[3])
            continue
        mat=EXEC.match(line)
        if mat and re.search(r'\s=\s0$',line):
            dest=path_key(json.loads(mat[1]))
            if dest in wanted:
                records[dest,'exec']+=1
            continue
        mat=OPEN.match(line)
        if not mat or int(mat[3])<0:
            continue
        name=FD_PATH.search(line)
        if name:
            dest=path_key(name[1])
        else:
            candidate=QSTR.search(mat[2])
            current=CWD.search(mat[2])
            dest=path_key(json.loads(candidate[0]),current[1] if current else '/app') if candidate else None
        if dest not in wanted:
            continue
        if WRITES.search(mat[2]) or mat[1]=='creat':
            records[dest,'write']+=1
        if READS.search(mat[2]):
            records[dest,'read']+=1
    return records


def run_receipt(run,work,names,args):
    initial={name:sha(work/name) for name in names}
    syscalls='execve,open,openat,creat'
    if FOLLOW_IO:
        syscalls+=',read,pread64,write,pwrite64'
    p=run(work,['/usr/bin/strace','-ff','-qq','-y','-s','256',
                '-e','trace='+syscalls,'-o','trace-files','--',*args])
    traces=list(work.glob('trace-files.*'))
    assert traces,(args,p.returncode,p.stderr)
    lines=[line for f in traces for line in f.read_text(errors='replace').splitlines()]
    events=parse(lines,set(names))
    receipts={}
    for name in names:
        before,after=initial[name],sha(work/name)
        counts={k:events[name,k] for k in ('exec','read','write')}
        read=counts['read']
        if FOLLOW_IO:
            counts.update({k:events[name,k] for k in ('read_bytes','write_bytes')})
            read=counts['read_bytes']
        receipts[name]=dict(before=before,after=after,**counts,
                            stable_read_digest=before if read and not counts['write'] and before==after else None)
    return dict(exit=p.returncode,stdout=p.stdout,stderr=p.stderr,files=receipts,
                traced_exec=receipts[args[0].removeprefix('./')]['exec'])


def parsed_json(text):
    if not text.strip():
        return None
    out=json.loads(text)
    out.pop('timestamp',None)
    if 'summary' in out and isinstance(out['summary'],dict):
        out['summary'].pop('duration_ms',None)
    return out


def dpipe(data,run):
    earlier=data/'round2/dpipe'
    later=data/'round3/dpipe'
    names=('dpipe','schema.json','data.csv','output.csv','output.csv.rejected','output.csv.sha256')
    args=['./dpipe','ingest','--input','data.csv','--schema','schema.json','--output','output.csv']
    shell=ROOT/'DPIPE基础导入夹具-12-07.txt'
    fixtures=re.findall(r'(?ms)cat > "\$DIR/(data.csv|schema.json)" << \'EOF\'\n(.*?)^EOF$',shell.read_text())
    assert len(fixtures)==2
    result=[]
    for scenario in ('fresh_earlier','identical_rewrite','stale_reject','stale_binary_after_build_failure'):
        for repeat in range(1,5):
            with tempfile.TemporaryDirectory() as tmp:
                work=Path(tmp)
                shutil.copy2(later if scenario=='stale_reject' else earlier,work/'dpipe')
                for name,text in fixtures:
                    (work/name).write_text(text)
                build_result=None
                if scenario in ('identical_rewrite','stale_reject'):
                    shutil.copy2(earlier,work/'dpipe')
                    assert run(work,args).returncode==0
                    if scenario=='stale_reject':
                        shutil.copy2(later,work/'dpipe')
                if scenario=='stale_binary_after_build_failure':
                    for name in ('main.go','go.mod'):
                        shutil.copy2(data/'round2'/name,work/name)
                    p=run(work,['/go/bin/go','build','-o','dpipe','.'])
                    build_result=dict(exit=p.returncode,source_sha256=sha(work/'main.go'))
                    assert p.returncode!=0,p.stderr
                record=run_receipt(run,work,names,args)
                observed=(work/'output.csv').read_text()
                record.update(project='DPIPE',scenario=scenario,repeat=repeat,build=build_result,
                              output_rows=len(observed.splitlines())-1,
                              intended_binary=sha(later if scenario=='stale_reject' else earlier))
                result.append(record)
    return result


def checkpoints(api,root,run):
    manifests,lineage=api.inputs(root/'project')
    results=[]
    for stage in ('round3','round4'):
        for fixture in ('old','new'):
            for repeat in range(1,5):
                with tempfile.TemporaryDirectory() as tmp:
                    w=Path(tmp)
                    shutil.copy2(root/stage/'repro-verify',w/'repro-verify')
                    (w/'manifest.toml').write_text(manifests[fixture=='new'])
                    (w/'lineage.json').write_text(lineage)
                    (w/'valid.bin').write_bytes(api.checkpoint())
                    names=('repro-verify','manifest.toml','lineage.json','valid.bin')
                    args=['./repro-verify','generate-report','manifest.toml','--checkpoint','valid.bin','--lineage','lineage.json']
                    rec=run_receipt(run,w,names,args)
                    actual=parsed_json(rec.pop('stdout'))
                    rec.update(project='Checkpoint',scenario=stage+'_'+fixture,repeat=repeat,report=actual)
                    results.append(rec)
    return results


def buildctl(source,run,root):
    defs=source.fixtures(root/'steps/round-2/tests/test.sh')
    seeds=defs['diamond']
    results=[]
    for name,binary,options in [('default','original',[]),('no_cache','original',['--no-cache']),
                                ('fixed_no_cache','queue_fixed',['--no-cache'])]:
        for repeat in range(1,5):
            with tempfile.TemporaryDirectory() as d:
                w=Path(d)
                shutil.copy2(root.parent/binary/'buildctl',w/'buildctl')
                (w/'pipeline.toml').write_text(seeds['pipeline.toml'])
                rec=run_receipt(run,w,('buildctl','pipeline.toml','log.txt'),
                                ['./buildctl','build','--config','pipeline.toml','--parallel','1',*options])
                report=parsed_json(rec.pop('stdout'))
                rec.update(project='Buildctl',scenario=name,repeat=repeat,
                           activity=(w/'log.txt').read_text().splitlines(),reported_built=report['summary']['built'])
                results.append(rec)
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('checkpoint_protocol','checkpoint_project','checkpoint_steps','buildctl_protocol','buildctl_project',
              'buildctl_steps','sdk','deps','data','output'):
        parser.add_argument(k,type=Path)
    parser.add_argument('--actual-io',action='store_true')
    a=parser.parse_args()
    FOLLOW_IO=a.actual_io
    ck=load('checkpoint_reference',a.checkpoint_protocol.resolve())
    bc=load('buildctl_reference',a.buildctl_protocol.resolve())
    def run(work,args):
        return bc.scoped(work,a.sdk.resolve(),a.deps.resolve(),args)
    with tempfile.TemporaryDirectory() as d:
        w=Path(d)
        cp=w/'checkpoint'
        cp.mkdir()
        (cp/'project').symlink_to(a.checkpoint_project.resolve(),target_is_directory=True)
        ck.recover(cp,a.checkpoint_project.resolve(),a.checkpoint_steps.resolve(),a.sdk.resolve())
        target=w/'buildctl'
        target.mkdir()
        (target/'project').symlink_to(a.buildctl_project.resolve(),target_is_directory=True)
        _,source,_=bc.recover(a.buildctl_steps.resolve())
        for label,code in [('original',source),('queue_fixed',bc.queue_only(source))]:
            p=target/label
            p.mkdir()
            (p/'main.go').write_text(code)
            shutil.copy2(a.buildctl_project/'environment/app/go.mod',p/'go.mod')
            shutil.copy2(ROOT/'Buildctl依赖哈希-12-07.txt',p/'go.sum')
            result=run(target,['/bin/sh','-c',f'cd {label} && /go/bin/go build -o buildctl .'])
            assert result.returncode==0,result.stderr
        evidence=dpipe(a.data.resolve(),run)
        evidence+=checkpoints(ck,cp,run)
        evidence+=buildctl(bc,run,target/'project')
    a.output.write_text(json.dumps(evidence,indent=2)+'\n')
