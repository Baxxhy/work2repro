"""Read declarations from the original AST before masking removes nested nodes."""
from pathlib import Path
import sys
for directory in map(Path,sys.argv[1:]):
    path = directory/"hide_runtime.py"
    old = path.read_text()
    needle = "tree = ast.parse(dst.read_text())"
    assert old.count(needle)==1
    new = old.replace(needle,"tree = ast.parse(path.read_text())")
    compile(new,str(path),"exec")
    path.write_text(new)
