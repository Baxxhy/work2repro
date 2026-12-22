"""Resume only failed compilations using identical cached expressions and assertion code."""
import ast,os,sys,runpy,json,shutil,hashlib
from pathlib import Path
sys.path.append(os.environ["LANGSITE"])
import agents,replay,channel
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

release=Path(os.environ["HERE"]).parent
group=release/"trace-mutant"
raw=group/"raw"
failed,=raw.glob("*/error.txt")
orig=failed.parent
assert "Oracle failed to execute" in failed.read_text()
assert not (orig/"final.py").exists()
stem=orig.name
out,=group.glob("runs/*/baseline_output/*/"+stem+".json")
assert not read(out)["certificates"]
saved=group/"compat-original"
saved.mkdir()
shutil.copyfile(out,saved/out.name)
shutil.move(str(orig),str(saved/stem))
old=saved/stem
unchanged={f:digest(f) for f in out.parent.glob("*.json") if f!=out}
assert len(unchanged)==9
def generate(s,*args):
    assert s.dest.name==stem
    for f in old.iterdir():
        if f.name in ("error.txt","prompt.txt"):continue
        if f.is_file():shutil.copyfile(f,s.dest/f.name)
        else:shutil.copytree(f,s.dest/f.name)
    files=sorted(old.glob("exec*.py"))
    s.tools=len(files)
    s.cost=read(old/"cost.json")
    last=files[-1]
    assert "SyntaxError: f-string" in read(last.with_suffix(".json"))["output"]
    program=last.read_text()
    law=sorted(old.glob("*-oracle-law/answer.json"))[-1]
    contract=read(law.parent/"request.json")["data"]
    class Cached:
        def ask(self,role,*args):
            assert role=="oracle-law"
            return read(law)
    new=agents.make_laws(Cached(),contract,contract["support"])
    start=program.rindex("def _laws(")
    end=program.rindex("\nprint('SPEC_RESULT=")
    patched=program[:start]+new+program[end:]
    assert ast.dump(ast.parse(program))==ast.dump(ast.parse(patched))
    records=agents.read_result(s.run(patched))
    assert records and not agents.feedback(records)
    channel.save(s.dest/"audit2.json",records)
    channel.save(s.dest/"decision.json",dict(attempt=2,signals=[],accepted=False,permissions={},compat=True))
    code=patched.split("\n"+agents.source(replay)+"\n",1)[0]
    assert "def check_case(" in code and "def _laws(" not in code
    assert read(sorted(old.glob("*-oracle/answer.json"))[-1])["judge"] in code
    print("AST equal. No new model calls. Records",len(records),flush=True)
    return code
agents.generate=generate
sys.argv=["official.py","trace","mutant","2"]
try:runpy.run_path(str(release/"SpecTrace/official.py"),run_name="__main__")
finally:
    assert all(digest(f)==v for f,v in unchanged.items())
    assert read(out)["certificates"]
    print("Verified unchanged 9 cached submissions and restored",stem,flush=True)
