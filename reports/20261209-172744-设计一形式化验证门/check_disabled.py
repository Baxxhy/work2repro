"""Compare both adapter entry points on the same synthetic, already masked task."""
from contextlib import nullcontext
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

def exercise(folder):
    trace=[]
    marker=object()
    class Adapter:
        model='gpt-6-luna'
        def enforced_max_steps(self): return 80
        def run(self,container,task,prompt,timeout,*,resume_from):
            trace.append(('generate',prompt,timeout,resume_from))
            return marker
    def compile_prompt(cli,model,prompt,spec,signatures,dest):
        trace.append(('compile',model,prompt,spec,signatures,dest.relative_to(folder).as_posix()))
        return 'rendered prompt'
    def stub(name,**attrs):
        mod=ModuleType(name)
        mod.__dict__.update(attrs)
        return mod
    modules={'eval_pipeline.adapters.codex':stub('codex',CodexAdapter=Adapter),
             'featurebench.harness.container':stub('container',copy_to_container=lambda *_:None),
             'compile_requirement':stub('compiler',compile_and_render=compile_prompt),
             'fv_gate':None}
    with patch.dict(sys.modules,modules), TemporaryDirectory() as tmp, patch.dict(os.environ,{'SPEC_ENABLE_FV':'0','SPEC_INTERFACE_AUDIT':tmp}):
        definition=importlib.util.spec_from_file_location('native',folder/'native_adapter.py')
        module=importlib.util.module_from_spec(definition)
        definition.loader.exec_module(module)
        module.checked=lambda *_:b'[{"signatures":["def sample(x):"]}]'
        module.native_client=lambda *_:nullcontext()
        task=SimpleNamespace(instance_id='example',surviving_specs=[SimpleNamespace(spec={'text':'nonnegative'},spec_id='S1')])
        container=SimpleNamespace(reload=lambda:None,attrs={'HostConfig':{'NetworkMode':'none'}},image=SimpleNamespace(id='example'))
        result=module.NativeCodex().run(container,task,'official',37,resume_from=None)
        assert result is marker
        trace.append(json.loads((Path(tmp)/'example_S1.json').read_text()))
    return trace
original,installed=map(lambda s:Path(s).resolve(),sys.argv[1:])
assert exercise(original)==exercise(installed)
for name in ('compile_requirement.py','mask_view.py','hide_runtime.py','run_hidden.py'):
    assert (original/name).read_bytes()==(installed/name).read_bytes()
print('disabled adapter parity passed')
