"""Isolate variable syntax and cycle diagnostics in Buildctl archive stage 1 and 2."""
import argparse
import ast
import json
from pathlib import Path
import re
import shlex
import shutil
import tempfile

from common import command, heredoc, replace_once, scoped, sha

CONDITIONS = ("old", "new", "variables", "cycle", "both")
ROOT = Path(__file__).resolve().parent


def check(r):
    assert r.returncode == 0, (r.returncode, r.stderr, r.stdout)


def load(trace):
    raw = [(trace/f'round-{i}/agent/trajectory.json').read_bytes() for i in (1,2)]
    return [json.loads(s) for s in raw], [sha(s) for s in raw]


def apply_python(work,sdk,deps,script):
    syntax = ast.parse(script)
    for node in ast.walk(syntax):
        if isinstance(node, ast.Import):
            assert all(n.name=='re' for n in node.names)
        assert not isinstance(node, ast.ImportFrom)
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='open':
            assert ast.literal_eval(node.args[0])=='/app/main.go'
    p=work/'patch.py'
    p.write_text(script)
    check(scoped(work,sdk,deps,['/usr/bin/python3','-I','patch.py']))
    p.unlink()


def recover(work,sdk,deps,trace):
    (r1,r2),hashes=load(trace)
    p=work/'main.go'
    p.write_text(heredoc(command(r1,7,0),'GOEOF'))
    apply_python(work,sdk,deps,heredoc(command(r1,12,1),'PYEOF'))
    # The terminal's final source excerpt places one declaration before resultsMu.Lock.
    # The literal text transform also inserts an earlier duplicate when indentation is preserved.
    code=p.read_text()
    code,n=re.subn(r"(?m)^.*cacheKey := cacheKey.*\n","",code)
    assert n==1
    anchor='\t\t\t// Compute cache key AFTER deps have completed\n'
    assert code.count(anchor)==1 and code.count('\t\t\tcacheKey := computeCacheKey(target, configDir)\n')==1
    p.write_text(code.replace(anchor,''))
    apply_python(work,sdk,deps,shlex.split(command(r1,31,0))[2])
    old=p.read_text()
    new=''.join(heredoc(command(r2,i,int(i==39)),'EOF') for i in range(39,56))
    return old,new,hashes


def restore_variables(code):
    code=replace_once(code,'\t"path/filepath"\n','\t"path/filepath"\n\t"regexp"\n')
    old=re.search(r'(?ms)^func expandVariables\(.*?^\}\n',code)[0]
    fix=r'''var buildVar = regexp.MustCompile(`\$\{[^{}]+\}`)

func expandVariables(s string, vars map[string]string) (string, error) {
    var err error
    result := buildVar.ReplaceAllStringFunc(s, func(token string) string {
        key := token[2:len(token)-1]
        if val, ok := vars[key]; ok { return val }
        err = fmt.Errorf("unresolved variable reference: %s", token)
        return ""
    })
    return result, err
}
'''
    return replace_once(code,old,fix)


def restore_cycle(code):
    start='\tvar dfs func(name string) error\n\tdfs = func(name string) error {\n\t\tcolor[name] = gray'
    code=replace_once(code,start,'''\tvar stack []string
    var dfs func(name string) error
    dfs = func(name string) error {
        stack=append(stack,name)
        defer func() { stack=stack[:len(stack)-1] }()
        color[name] = gray''')
    old='\t\t\t\treturn fmt.Errorf("cycle detected involving target %q", dep)'
    new='''                for i, n := range stack {
                    if n == dep {
                        path := append(append([]string{}, stack[i:]...), dep)
                        return fmt.Errorf("cycle detected: %s", strings.Join(path, " -> "))
                    }
                }
                return fmt.Errorf("cycle detected involving target %q", dep)'''
    return replace_once(code,old,new)


def parse_inputs(test):
    blocks=re.split(r"(?m)^# Test (\d+): [^\n]*$",test.read_text())
    parts=dict(zip(blocks[1::2],blocks[2::2],strict=True))
    out={}
    for num,name in [('6','cycle'),('13','env'),('18','cache'),('19','imports'),('27','missing_var')]:
        entries=re.findall(r'(?ms)^cat > "\$T[0-9]+/([^"]+)" << \'TOMLEOF\'\n(.*?)^TOMLEOF$',parts[num])
        if name=='cache':
            assert len(entries)==2 and all(k=='pipeline.toml' for k,_ in entries)
            out[name]=dict(pipeline=entries[0][1],prod=entries[1][1])
        else:
            out[name]=dict(entries)
            assert 'pipeline.toml' in out[name]
    return out


def invoke(work,sdk,dep):
    proc=scoped(work,sdk,dep,['./buildctl','build','--config','pipeline.toml'])
    report=json.loads(proc.stdout) if proc.stdout.strip().startswith('{') else {}
    return dict(exit=proc.returncode,error=proc.stderr.strip(),summary={k:v for k,v in report.get('summary',{}).items() if k!='duration_ms'},
                targets=[{k:v for k,v in t.items() if k!='duration_ms'} for t in report.get('targets',[])])


def content(work,name):
    p=work/name
    return p.read_text().splitlines() if p.is_file() else None


def valid_cycle(error):
    hit=re.search(r'cycle detected: ([abc](?: -> [abc])+)',error)
    if not hit:
        return False
    path=hit[1].split(' -> ')
    return len(path)==4 and path[0]==path[-1] and set(zip(path,path[1:]))=={('a','c'),('c','b'),('b','a')}


def observe(build,case,i,src,inputs,sdk,dep):
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        shutil.copy2(src/build/'buildctl', work/'buildctl')
        if case=='cache':
            rows=[]
            for key in ('pipeline','prod','prod'):
                (work/'pipeline.toml').write_text(inputs[key])
                value=invoke(work,sdk,dep)
                value.update(file=content(work,'out.txt'))
                rows.append(value)
            keys=[row['targets'][0].get('cache_key','') if row['targets'] else '' for row in rows]
            valid_keys=all(re.fullmatch(r'[0-9a-f]{64}',k) for k in keys)
            invalidation=all(r['exit']==0 for r in rows) and [r['file'] for r in rows]==[['dev'],['prod'],['prod']]
            repeat_hit=bool(rows[-1]['targets']) and rows[-1]['targets'][0].get('status')=='cached'
            passed=invalidation and valid_keys and keys[0]!=keys[1]==keys[2] and repeat_hit
            return dict(build=build,case=case,repeat=i,passed=passed,rows=rows,keys=keys,
                        changed_inputs_observed=invalidation,hit=repeat_hit)
        for name,text in inputs.items():
            p=work/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(text)
        res=invoke(work,sdk,dep)
        if case=='cycle':
            detected=res['exit']==1 and 'cycle detected' in res['error']
            res.update(detected=detected,passed=detected and valid_cycle(res['error']))
        elif case=='env':
            res.update(file=content(work,'env_out.txt'))
            res['passed']=res['exit']==0 and res['file']==['hello-from-env']
        elif case=='imports':
            res.update(file=content(work,'app.txt'), setup=content(work,'setup.txt'))
            res['passed']=res['exit']==0 and res['file']==['setup-done','app-done'] and res['setup']==['setup-done']
        else:
            res['passed']=res['exit']==1 and 'UNDEFINED_VAR' in res['error']
        return dict(build=build,case=case,repeat=i,**res)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('project','trace','sdk','deps','output'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    project,trace,sdk,dep=(getattr(a,k).resolve() for k in ('project','trace','sdk','deps'))
    with tempfile.TemporaryDirectory() as tmp:
        top=Path(tmp)
        old,new,hashes=recover(top,sdk,dep,trace)
        programs=dict(zip(CONDITIONS, (old,new,restore_variables(new),restore_cycle(new),
                                        restore_cycle(restore_variables(new))),strict=True))
        for name, source in programs.items():
            work=top/name
            work.mkdir()
            (work/'main.go').write_text(source)
            shutil.copy2(project/'environment/app/go.mod',work/'go.mod')
            shutil.copy2(ROOT/'归档依赖哈希-12-07.txt',work/'go.sum')
            check(scoped(top,sdk,dep,['/bin/sh','-c',f'cd {shlex.quote(name)} && /go/bin/go build -o buildctl .']))
        inputs=parse_inputs(project/'steps/round-2/tests/test.sh')
        cases=[observe(name,case,i,top,files,sdk,dep) for name in CONDITIONS
               for case,files in inputs.items() for i in range(1,7)]
    result=dict(trace_sha256=hashes,source_sha256={k:sha(v.encode()) for k,v in programs.items()},
                inputs=inputs,cases=cases)
    a.output.write_text(json.dumps(result,indent=2)+'\n')
