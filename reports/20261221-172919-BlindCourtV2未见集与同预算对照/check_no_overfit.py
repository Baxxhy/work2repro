"""Conservative source gates. Manual semantic review remains necessary."""
import ast,json,re,sys
from pathlib import Path
D=Path(__file__).resolve().parent
names=set(json.loads((D/'repositories.json').read_text()))
def scan(root):
    hits=[]
    for f in sorted(root.rglob('*.py')):
        s=f.read_text()
        tree=ast.parse(s)
        for i,line in enumerate(s.splitlines(),1):
            for name in names:
                if re.search(r'(?<![a-z0-9])'+re.escape(name)+r'(?![a-z0-9])',line,re.I):
                    hits.append((f.name,i,name))
            if re.search(r'\b\d{4}-\d{3}\b|\blv\d+_S\d+\b|literal_eval|span_gap|literal_alignment|no_confirmed_gain',line):
                hits.append((f.name,i,'forbidden'))
        for n in ast.walk(tree):
            if (isinstance(n,ast.Import) and any(a.name in ('re','regex') for a in n.names)) or (isinstance(n,ast.ImportFrom) and n.module in ('re','regex')):
                hits.append((f.name,n.lineno,'regex'))
    return hits
if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else D/'blindcourt'
    assert (root/'matrix.py').exists()
    hits=scan(root)
    print(json.dumps(dict(files=len(list(root.rglob('*.py'))),names=len(names),hits=hits)))
    sys.exit(bool(hits))
