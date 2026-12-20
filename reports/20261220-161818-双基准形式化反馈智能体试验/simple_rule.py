"""Post-hoc simple template baseline without SMT, limited to the same singleton and chunk adapters."""
from pathlib import Path
import hashlib
D=Path(__file__).resolve().parent
def rewrite(source):
 # Direct template rules for a one-property fixture, and for strict output chunks.
 source=source.replace("assert props.get(alias or 'total',{}).get(attr)==expected",
                       "assert len(props)==1 and next(iter(props.values())).get(attr)==expected")
 return source.replace('out=list(stream)','''out=[]
   for chunk in stream:
    if strict and b is not None:assert len(chunk)==b
    out.append(chunk)''')
for case in ('sg','te'):
 src=(D/(case+'_tests.py')).read_text()
 cand=rewrite(src)
 assert cand!=src
 final=(D/(case+'_checked.py')).read_text()
 assert cand==final
 print(case,'byte-identical',hashlib.sha256(cand.encode()).hexdigest())
