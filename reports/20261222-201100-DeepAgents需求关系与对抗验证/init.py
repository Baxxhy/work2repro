from pathlib import Path
p=Path('deepagents_base/backend.py')
s=p.read_text().replace("        if 'repo' in row:", """        for b in row.get('builds',[]):opts+=['-v',b]
        if 'repo' in row:""").replace("        save(p/'workspace.json'", """        for b in row.get('builds',[]):
            assert not docker('exec','-u','0',self.cid,'chmod','-R','a+rwX',b).returncode
        save(p/'workspace.json'""")
p.write_text(s)
for x in ['main.py','check.py']:
 p=Path('deepagents_base',x);p.write_text(p.read_text().replace('.private/runtime.json','.private/live.json'))
