from pathlib import Path as P
s=P('bound.py').read_text().replace("['/root/my_repo/src','/root/my_repo']","['/testbed/src','/testbed/backend/src','/testbed']").replace("startswith('/root/my_repo/')","startswith('/testbed/')")
s=s.replace("def apply(p,rev=False):","""import os
os.chdir('/testbed')
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip().startswith(d['commit'])
assert not sp.check_output(['git','status','-uno','--short'])
def apply(p,rev=False):""").replace("out[label]=json.loads(result.stdout)","out[label]=json.loads(result.stdout.split('RESULT_1220=')[-1].splitlines()[0])").replace('print(json.dumps(out))"""',"print('RESULT_1220='+json.dumps(out))\"\"\"")
P('checked.py').write_text(s)
