"""Create a fresh runnable sibling of the round-two pipeline, without old outputs."""
from pathlib import Path
import shutil
import sys
src,dst=map(Path,sys.argv[1:])
dst.mkdir()
for name in ('launch.sh','run_hidden.py','native_adapter.py','compile_requirement.py','mask_view.py','hide_runtime.py'):
    shutil.copy2(src/name,dst/name)
for name in ('fv_gate.py','factory_cases.py','z3_verifier.py','smoke_fv.py'):
    shutil.copy2(Path(__file__).parent/name,dst/name)
(dst/'audit').mkdir()
p=dst/'native_adapter.py'
s=p.read_text()
a='            with native_client(container,prompt_text,self.model,tmp):'
b='                return super().run(container,task,prompt_text,timeout,resume_from=resume_from)'
assert s.count(a)==s.count(b)==1
s=s.replace(a,'''            enabled=os.environ.get("SPEC_ENABLE_FV")=="1"
            dest=HERE/"plans"/stem
            if enabled:
                try:
                    from fv_gate import ask,prepare,finish
                    request=lambda instruction,data: ask(CLI,self.model,instruction,data)
                    old=(dest/"blueprint.json").read_text()
                    plan=prepare(dest,json.loads(old),json.loads((dest/"input.json").read_text()),request)
                    prompt_text=prompt_text.replace(old,json.dumps(plan,ensure_ascii=False,indent=2),1)
                except Exception:
                    enabled=False
'''+a).replace(b,'''                result=super().run(container,task,prompt_text,timeout,resume_from=resume_from)
            if enabled:
                for certificate in result.certificates.values():
                    certificate.code=finish(dest,certificate.code,request)
            return result''')
p.write_text(s)
p=dst/'launch.sh'
s=p.read_text().replace('set -eu','''set -eu
args=()
export SPEC_ENABLE_FV=0
for arg in "$@"; do
    if [[ "$arg" == "--enable-fv" ]]; then export SPEC_ENABLE_FV=1; else args+=("$arg"); fi
done
set -- "${args[@]}"''')
p.write_text(s)

# Separate enabled/disabled caches so repeated CLI calls cannot recycle opposite-arm tests.
s=p.read_text().replace('exec .venv/bin/python', """if [[ "$SPEC_ENABLE_FV" == 1 ]]; then
    export SPEC_INTERFACE_OUT="$r/output-fv" SPEC_INTERFACE_AUDIT="$r/audit-fv"
    mkdir -p "$SPEC_INTERFACE_AUDIT"
fi
exec .venv/bin/python""")
p.write_text(s)
p=dst/'native_adapter.py'
p.write_text(p.read_text().replace('HERE/"plans"/stem','HERE/("plans-fv" if os.environ.get("SPEC_ENABLE_FV")=="1" else "plans")/stem'))
