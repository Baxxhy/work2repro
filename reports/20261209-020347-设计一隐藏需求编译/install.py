from pathlib import Path
import sys,shutil
base,dest=map(Path,sys.argv[1:])
for name in ["native_adapter.py","run_hidden.py","launch.sh","mask_view.py","hide_runtime.py"]:
    shutil.copy2(base/name,dest/name)
p=dest/"hide_runtime.py";s=p.read_text().replace("import hashlib","import ast\nimport hashlib")
marker='            before = path.read_bytes()'
assert s.count(marker)==1
s=s.replace(marker,'''            signatures = []
            if path == target.resolve():
                tree = ast.parse(dst.read_text())
                nodes = {(n.name,n.lineno): n for n in ast.walk(tree)
                         if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
                for entry in defs:
                    name,line = entry.rsplit(":",1)[-1].rsplit("@",1)
                    n = nodes[name,int(line)]
                    n.decorator_list = []
                    n.body = [ast.Pass()]
                    signatures.append(ast.unparse(n).rsplit("\\n",1)[0])
'''+marker).replace('"targets": defs,','"targets": defs, "signatures": signatures,');p.write_text(s)
p=dest/"native_adapter.py";s=p.read_text()
marker='            with native_client(container,prompt_text,self.model,tmp):'
assert s.count(marker)==1
s=s.replace(marker,'''            from compile_requirement import compile_and_render
            signatures = [s for f in evidence["files"] for s in f["signatures"]]
            prompt_text = compile_and_render(CLI,self.model,prompt_text,targets[0].spec,
                                             signatures,HERE/"plans"/stem)
'''+marker);p.write_text(s)
(dest/"audit").mkdir()
