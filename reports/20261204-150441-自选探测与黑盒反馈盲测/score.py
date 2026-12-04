import ast,csv
from pathlib import Path
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261204-144516*')
def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))
def group(table,i):
    return [r for r in table if int(r['suite'])==i]
def score(sub):
    valid=all(r['native']==r['expected'] and r['unique_suite']=='True' for r in sub)
    return ''.join(str(int(valid and any(r[k]!=r['native'] for r in sub))) for k in ('counting_error','range_error','strict_error'))
def baskets(sub):
    return {ast.literal_eval(r['quantities']) for r in sub}
orig=rows(source/'原生回放-12-04.csv')
queries=rows(root/'查询结果-12-04.csv')
final=rows(root/'原生回放-12-04.csv')
with (root/'配对变化-12-04.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','initial','queries_only','queries_with_response','new_probes','new_probes_used_without','new_probes_used_with'])
    for i in range(1,10):
        a,b,c=group(orig,i),group(final,i),group(final,i+9)
        assert len(a)==len(b)==len(c)==4
        new=baskets(group(queries,i))-baskets(a)
        w.writerow([i,score(a),score(b),score(c),len(new),len(new&baskets(b)),len(new&baskets(c))])
