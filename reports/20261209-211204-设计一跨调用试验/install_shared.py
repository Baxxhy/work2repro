import shutil,sys
from pathlib import Path
src,dst,transport=map(Path,sys.argv[1:])
dst.mkdir()
for name in ('launch.sh','native_adapter.py','run_hidden.py','hide_runtime.py','mask_view.py','compile_requirement.py'):
    shutil.copy2(src/name,dst/name)
for name in ('fv_gate.py','z3_verifier.py','factory_cases.py'):
    shutil.copy2(transport/name,dst/name)
shutil.copy2(Path(__file__).with_name('shared_choice.py'),dst)
(dst/'audit').mkdir()
p=dst/'native_adapter.py'
s=p.read_text()
a='            with native_client(container,prompt_text,self.model,tmp):'
b='                return super().run(container,task,prompt_text,timeout,resume_from=resume_from)'
assert s.count(a)==s.count(b)==1
p.write_text(s.replace(a,'''            shared = os.environ.get("SPEC_SHARED_CHOICE") == "1"
            if shared:
                from fv_gate import ask
                from shared_choice import compile_choice,attach
                report = HERE/"plans"/stem/"shared_choice.json"
                decision = compile_choice(dict(requirement=targets[0].spec["text"],target_signatures=signatures),
                                          lambda prompt,data: ask(CLI,self.model,prompt,data))
                report.write_text(json.dumps(decision,indent=2))
'''+a).replace(b,'''                result=super().run(container,task,prompt_text,timeout,resume_from=resume_from)
            if shared:
                decision['attached']=False
                for cert in result.certificates.values():
                    try:
                        patched=attach(cert.code,decision)
                        decision['attached'] |= patched!=cert.code
                        cert.code=patched
                    except (ValueError,TypeError,SyntaxError):
                        decision['fallback']='unsupported certificate'
                report.write_text(json.dumps(decision,indent=2))
            return result'''))
# Keep future cache reuse within each arm (the caller can still override output-dir).
p=dst/'launch.sh'
s=p.read_text()
marker='exec .venv/bin/python'
assert s.count(marker)==1
p.write_text(s.replace(marker,'''if [[ "${SPEC_SHARED_CHOICE:-0}" == 1 ]]; then
    export SPEC_INTERFACE_OUT="$r/output-shared" SPEC_INTERFACE_AUDIT="$r/audit-shared"
    mkdir -p "$SPEC_INTERFACE_AUDIT"
fi
'''+marker))
p=dst/'native_adapter.py'
p.write_text(p.read_text().replace('HERE/"plans"/stem','HERE/("plans-shared" if os.environ.get("SPEC_SHARED_CHOICE")=="1" else "plans")/stem'))
