from pathlib import Path
import json,sys,os,subprocess,tempfile,itertools,csv
p=Path(__file__).resolve().parent
if sys.argv[1]=='child':
    from pathspec import GitIgnoreSpec
    print(json.dumps([GitIgnoreSpec.from_lines(c['patterns'],backend='simple').match_file(c['path']) for c in json.load(sys.stdin)]));sys.exit()
root=Path(sys.argv[1])
rows=[]
def add(label,patterns,path,tracked=False):
    rows.append(dict(label=label,patterns=patterns,path=path,tracked=tracked))
for t,par,e in itertools.product((False,True),repeat=3):
    add(''.join(str(int(x)) for x in (t,par,e)),['dir/' if par else 'dir/*']+(['!dir/item.txt'] if e else []),'dir/item.txt',t)
for loc in ['.hidden','vendor/keep.txt','vendor/.cache/y.txt','vendor/deps/npm/node_modules/keep.txt','vendor/deps/npm/node_modules/.bin/x.txt','vendor/deps/npm/node_modules/.bin/.hide.txt','node_modules/.bin/z.txt']:
    add('pr144-control',['.*','!**/node_modules/**'],loc)
for outer,ancestor,leaf in itertools.product(('vendor','node_modules'),('bin','.bin'),('x.txt','.x.txt')):
    add('controlled-path',['.*','!**/node_modules/**'],f'{outer}/{ancestor}/{leaf}')
for i in range(1,7):
    suite=p/(f'pred-{i:02}.json' if i<=3 else f'extra-{i-3:02}.json')
    if not suite.exists():continue
    cases=json.loads(suite.read_text())['cases']
    assert len(cases)==len({c['path'] for c in cases})==4
    for c in cases:
        parts=Path(c['path']).parts
        assert parts and not Path(c['path']).is_absolute() and not {'..','.git'}.intersection(parts) and type(c['ignored']) is bool
        add(f'blind-{i}',['.*','!**/node_modules/**'],c['path'])
        rows[-1]['expected']='ignored' if c['ignored'] else 'untracked'
for r in rows:
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        def git(*cmd):
            return subprocess.check_output(['git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','-c','core.excludesFile=/dev/null','-c','core.hooksPath=/dev/null',*cmd],cwd=wd,env={'PATH':os.defpath,'GIT_CONFIG_NOSYSTEM':'1','LC_ALL':'C'},text=True)
        git('init','-q')
        f=wd/r['path'];f.parent.mkdir(exist_ok=True,parents=True);f.write_text('initial')
        if r['tracked']:git('add','--',r['path']);git('commit','-qm','fixture')
        f.write_text('modified content');(wd/'.gitignore').write_text('\n'.join(r['patterns'])+'\n')
        st=git('status','--porcelain=v1','--ignored','--untracked-files=all','--',r['path']).rstrip('\n')
        assert st[3:]==r['path'],st
        r['git']={' M':'modified','!!':'ignored','??':'untracked'}[st[:2]]
        git('add','-A');in_index=r['path'] in git('ls-files').splitlines()
        assert in_index==(r['git']!='ignored')
for tag in ('f404ca4','1f65b8d'):
    for side in ('before','after'):
        product=root/tag/side
        env=dict(os.environ,PYTHONPATH=str(product))
        answers=json.loads(subprocess.check_output([sys.executable,__file__,'child'],input=json.dumps(rows),env=env,text=True))
        for r,ans in zip(rows,answers,strict=True):
            assert type(ans) is bool
            r[tag+'_'+side]='modified' if r['tracked'] else 'ignored' if ans else 'untracked'
with (p/'逐路径对照-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
for tag in ('f404ca4','1f65b8d'):
    print(tag,'historical diff',[(r['label'],r['path']) for r in rows if r[tag+'_before']!=r[tag+'_after']])
    for i in range(1,7):
        cs=json.loads((p/f'frozen/pred-{i:02}.json').read_text())['cases']
        found=[]
        for c in cs:
            key=''.join(str(int(c[k])) for k in ('tracked','parent','exception'))
            row=next(r for r in rows if r['label']==key)
            assert c['expected']==row['git']==row[tag+'_after']
            if row[tag+'_before']!=c['expected']:found.append(key)
        print(i,found)

for i in range(1,7):
    suite=[r for r in rows if r['label']==f'blind-{i}']
    if suite:
        print('blind',i,'correct',sum(r['expected']==r['git'] for r in suite),'before_after_diff',sum(r['1f65b8d_before']!=r['1f65b8d_after'] for r in suite),'fixed_matches_git',all(r['1f65b8d_after']==r['git'] for r in suite))
