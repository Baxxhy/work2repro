"""Build a new sibling run. Materialize only linked, same-interface requirement text."""
from pathlib import Path
import json
import shutil
import sys

base, dest = map(Path,sys.argv[1:])
dest.mkdir()
(dest/'audit').mkdir()
for name in ['run_hidden.py','native_adapter.py','hide_runtime.py','mask_view.py','launch.sh']:
    shutil.copy2(base/name,dest/name)
for name in ['parameterized.py','relational_smt.py','isolated.py','check.py','status.py']:
    shutil.copy2(Path(__file__).with_name(name),dest/name)

launcher=dest/'launch.sh'
launcher.write_text(launcher.read_text().replace('127.0.0.1:31915','127.0.0.1:7890'))

def patch(file, before, after):
    path=dest/file
    text=path.read_text()
    assert text.count(before)==1,before
    text=text.replace(before,after)
    compile(text,str(path),'exec')
    path.write_text(text)

# Parse only the already masked view for public declarations and docstrings.
patch('hide_runtime.py','import hashlib','import ast\nimport hashlib')
patch('hide_runtime.py','            before = path.read_bytes()', '''            interfaces = []
            if path == target.resolve():
                masked = ast.parse(dst.read_text())
                locations = {item.rsplit(":", 1)[-1] for item in defs}
                for node in ast.walk(masked):
                    if not isinstance(node, (ast.FunctionDef,ast.AsyncFunctionDef)):
                        continue
                    if f"{node.name}@{node.lineno}" not in locations:
                        continue
                    doc = ast.get_docstring(node,clean=False)
                    node.body = [ast.Pass()]
                    node.decorator_list = []
                    interfaces.append([ast.unparse(node).rsplit("\\n",1)[0],doc])
            before = path.read_bytes()''')
patch('hide_runtime.py','"targets": defs,','"targets": defs, "interfaces": interfaces,')
marker='            with native_client(container,prompt_text,self.model,tmp):'
patch('native_adapter.py',marker,'''            from parameterized import augment
            prompt_text = augment(CLI,self.model,prompt_text,targets[0].spec,task.instance_id,
                                  evidence["files"],HERE/"decisions"/stem)
'''+marker)
marker='                return super().run(container,task,prompt_text,timeout,resume_from=resume_from)'
patch('native_adapter.py',marker,'''                result = super().run(container,task,prompt_text,timeout,resume_from=resume_from)
            from parameterized import bind
            for cert in result.certificates.values():
                cert.code = bind(HERE/"decisions"/stem,cert.code)
            return result''')
marker='cli = Path.home()/".local/bin/codex"'
patch('run_hidden.py',marker,'''from threading import BoundedSemaphore
from eval_pipeline import task_state
disk_slots = BoundedSemaphore(3)
original_setup = MutationDockerRunner.setup_instance
original_cmd = task_state._run_cmd

def limited_setup(self, pipeline_input):
    with disk_slots:
        return original_setup(self,pipeline_input)

def limited_index(container,command,timeout=60):
    if command == "cd /testbed && git add -A":
        with disk_slots:
            return original_cmd(container,command,timeout=max(timeout,600))
    return original_cmd(container,command,timeout=timeout)

MutationDockerRunner.setup_instance = limited_setup
task_state._run_cmd = limited_index

'''+marker)

def interfaces(spec):
    return {(m['file'],m['function']) for m in spec['code_mapping']
            if m['function'] != 'module-level import'}

lite={tuple(line.split()) for line in Path('data/lite_set.tsv').read_text().splitlines()
      if line.strip() and not line.startswith('#')}
assert len(lite)==100
index={}
manifest,=base.glob('output/runs/*/eval_tasks.jsonl')
for line in manifest.read_text().splitlines():
    task=json.loads(line)
    instance=task['instance_id']
    specs=[item['spec'] for item in task['surviving_specs']]
    for spec in specs:
        if (instance,spec['spec_id']) not in lite:
            continue
        targets=interfaces(spec)
        same=[s for s in specs if s['spec_id']!=spec['spec_id'] and interfaces(s)&targets]
        terms=set(spec['text'].lower().split())
        same.sort(key=lambda s:len(terms.intersection(s['text'].lower().split())),reverse=True)
        index[instance+'_'+spec['spec_id']]={'related_'+s['spec_id']:s['text'][:1400] for s in same[:6]}
assert len(index)==100
(dest/'related.json').write_text(json.dumps(index,indent=2))
print('linked',sum(bool(v) for v in index.values()),'of',len(index))
