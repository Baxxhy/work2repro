import csv,itertools,os,subprocess,tempfile
from pathlib import Path
d=Path(__file__).resolve().parent
rows=[]
for tracked,parent,exception in itertools.product((False,True),repeat=3):
    row=dict(tracked=tracked,parent=parent,exception=exception)
    for name,exclude_parent in [('reference',parent),('always_parent',True),('always_children',False)]:
        with tempfile.TemporaryDirectory() as tmp:
            repo=Path(tmp);target=repo/'dir/item.txt'
            env={'PATH':os.defpath,'GIT_CONFIG_NOSYSTEM':'1','LC_ALL':'C'}
            def git(*cmd):
                return subprocess.check_output(['git','-c','user.email=fixture@example.invalid','-c','user.name=Fixture','-c','core.excludesFile=/dev/null','-c','core.hooksPath=/dev/null',*cmd],cwd=repo,env=env,text=True)
            git('init','-q')
            target.parent.mkdir();target.write_text('initial\n')
            if tracked:
                git('add','--','dir/item.txt');git('commit','-qm','fixture')
            target.write_text('modified content\n')
            patterns=['dir/' if exclude_parent else 'dir/*']
            if exception:patterns.append('!dir/item.txt')
            (repo/'.gitignore').write_text('\n'.join(patterns)+'\n')
            state=git('status','--porcelain=v1','--ignored','--untracked-files=all','--','dir/item.txt').rstrip('\n')
            assert state[3:]=='dir/item.txt',state
            row[name]={' M':'modified','!!':'ignored','??':'untracked'}[state[:2]]
    assert row['reference']==('modified' if tracked else 'untracked' if exception and not parent else 'ignored'),row
    rows.append(row)
with (d/'真实状态-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
print(*rows,sep='\n')
