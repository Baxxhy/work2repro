import csv
import json
from pathlib import Path

base = Path(__file__).resolve().parent.parent

def read(prefix, name):
    folder, = base.glob(prefix + '*')
    with (folder / name).open() as stream:
        return list(csv.DictReader(stream)) if name.endswith('.csv') else json.load(stream)

results = []
def record(project, suite, fault, observed, normal_ok, variant_ok, constructible=True):
    results.append([project, suite, fault, any(observed), any(a and not b for a,b in zip(normal_ok,variant_ok)),
                    any(b and not a for a,b in zip(normal_ok,variant_ok)), constructible and all(normal_ok),
                    constructible and all(normal_ok) and not all(variant_ok)])

def groups(rows):
    for suite in sorted({r['suite'] for r in rows}):
        yield suite, [r for r in rows if r['suite']==suite]

for suite, rows in groups(read('20261204-141410','逐路径-12-04.csv')):
    record('pathspec',suite,'189',[r['before']!=r['after'] for r in rows],
           [r['expected']==r['after'] for r in rows],[r['expected']==r['before'] for r in rows],
           all(r['coexist']=='True' for r in rows))

logs = read('20261204-142855','原生逐例结果-12-04.json')
failed = {k:set(map(tuple,v['failed_ids'])) for k,v in logs.items()}
for suite, rows in groups(read('20261204-142855','配置核算-12-04.csv')):
    ids = [(int(suite),int(r['case'])) for r in rows]
    record('Sylius',suite,'strict',[r['high_boundary']=='True' for r in rows],
           [i not in failed['normal'] for i in ids],[i not in failed['strict'] for i in ids])

for suite, rows in groups(read('20261204-144516','原生回放-12-04.csv')):
    for fault in ('counting_error','range_error','strict_error'):
        record('Oscar',suite,fault,[r['native']!=r[fault] for r in rows],
               [r['expected']==r['native'] for r in rows],[r['expected']==r[fault] for r in rows])

with Path(__file__).with_name('诊断明细-12-04.csv').open('w') as stream:
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(['project','suite','variant','distinguishing_input','correct_witness','reversed_witness','suite_valid','suite_rejects_variant_correctly'])
    writer.writerows(results)
for project in ('pathspec','Sylius','Oscar'):
    group = [r for r in results if r[0]==project]
    print(project,len(group),[sum(row[i] for row in group) for i in range(3,8)])
