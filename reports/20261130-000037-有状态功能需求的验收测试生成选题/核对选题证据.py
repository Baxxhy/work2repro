from pathlib import Path
import csv, json, sys
from collections import Counter

def read_table(path, sep):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter=sep))

def main():
    repo = Path(sys.argv[1])
    here = Path(__file__).resolve().parent
    sources = repo / 'reports'
    frozen = sources / '20261128-221808-需求驱动检错方法先例与可用样本' / '首轮冻结样本-11-28.tsv'
    cases = [row for row in read_table(frozen, '\t') if row['benchmark'] == 'Req2Test']
    with (repo / 'data/test-generation-20261114/req2test-tasks.jsonl').open() as stream:
        tasks = {row['instance_id']: row for row in map(json.loads,stream)}
    known_file = sources / '20261116-100400-全量复核与三项痛点' / '八条业务缺口与主机制-11-16.csv'
    known = {row['instance_id']: row['mechanism'] for row in read_table(known_file, ',')}
    screened = read_table(here / '冻结需求逐条筛查-11-30.tsv', '\t')
    assert len({r['任务'] for r in screened}) == len(screened) == len(cases) == 44
    assert {r['任务'] for r in screened} == {r['task'] for r in cases}
    for row in screened:
        task = tasks[row['任务']]
        assert row['原场景标题'] == task['requirement']['scenario']['title']
        assert row['项目'] == task['project']
        assert row['原案机制'] == known.get(row['任务'], '')
    included = [r for r in screened if r['纳入'] == '内']
    project_counts = Counter(r['项目'] for r in included)
    assert len(included) == 15 and len(project_counts) == 6
    assert len(known) == 8 and sum(bool(r['原案机制']) for r in included) == 5
    effects = [r for r in included if r['状态效果检查有已知缺口'] == '有记录']
    assert len(effects) == 4 and len({r['项目'] for r in effects}) == 4
    print(f'逐条核验 {len(screened)} 条，符合范围 {len(included)} 条，分布为 {dict(project_counts)}。')
    print('四个状态效果检查缺口分别来自 ' + '、'.join(r['项目'] for r in effects))

if __name__ == '__main__':
    main()
