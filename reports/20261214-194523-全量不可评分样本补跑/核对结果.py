"""在归档目录中离线核对任务分母、原样回放、分臂记录和汇总。"""
import csv, json, re
from collections import Counter
from pathlib import Path
d = Path(__file__).resolve().parent

def read_table(name):
    with (d / (name + '-12-14.tsv')).open() as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    data = {(x['id'], x['spec']): x for x in rows}
    assert len(data) == len(rows) == 59
    return data

old = read_table('逐条诊断')
assert Counter(x['action'] for x in old.values()) == {'generate':25, 'replay':34}
assert sum(int(x['expected_runs']) for x in old.values()) == 232
assert sum(x['has_test']=='0' for x in old.values()) == 21
assert Counter(x['cause'] for x in old.values()) == {
    'git_generation':9, 'git_replay':25, 'missing_replay':7, 'git_cleanup_409':1,
    'patch_replay':1, 'class_mapping':2, 'no_submission':3, 'no_parsed_submission':7,
    'empty_factory':1, 'astropy_fset':1, 'pandas_private_api':1, 'timedelta_value':1}
print('原始不可评分 59/291，涉及',len(set(x['project'] for x in old.values())),'个项目，计划 232 份回放')
for phase in ('首轮', '追加'):
    if not (d/(phase+'汇总-12-14.json')).exists():
        print(phase,'正式分数待实验完成后核对')
        continue
    info = json.loads((d/(phase+'汇总-12-14.json')).read_text())
    tab = read_table(phase+'补跑结果')
    assert old.keys() == tab.keys()
    assert info['unchanged'] == 232
    assert info['original']['certs'] == info['merged']['certs'] == 291
    for k,x in tab.items():
        assert x['cause'] == old[k]['cause']
        if phase == '首轮':
            assert (x['source']=='replay') == (old[k]['action']=='replay')
        elif first[k] != x:
            assert first[k]['scorable']=='0' and x['source'].startswith('extra')
        if x['source']=='replay':
            assert old[k]['baseline_sha256'] == x['result_sha256']
        else:
            assert x['hidden'].startswith('hidden_verified') or (x['source']=='extra1_gen' and x['hidden']=='format_only_kwargs')
        assert re.fullmatch('[a-f0-9]{64}',x['result_sha256'])
        assert int(x['completed']) == int(old[k]['expected_runs'])
        assert x['technical']=='-' and x['gold']!='-' and x['mutant']!='-'
        assert int(x['completed']) == 2+(0 if x['controls']=='-' else len(x['controls'].split(',')))
        assert int(x['sound']) == int(x['valid'] == '1' and x['cross']=='0')
        assert int(x['valid']) <= int(x['scorable'])
    counts = {c:sum(int(x[c]) for x in tab.values()) for c in ('scorable','valid','sound','detected','fp','cross','completed')}
    assert info['merged']['scorable'] == 232 + counts['scorable']
    assert info['merged']['sound'] == 89 + counts['sound']
    assert info['merged']['valid'] == 92 + counts['valid']
    assert info['merged']['cross_firings'] == 53 - info['original_controls_59'] + counts['cross']
    assert sum(int(x['mutant'] in ('assertion','test_exception') and x['gold']=='passed') for x in old.values()) == 0
    print(phase,counts,'原232条保持一致，合并后',info['merged'])
    if phase=='首轮':
        first=tab
for f in d.glob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)', f.read_text()):
        assert (d/target).is_file(),target
for f in d.glob('*.py'):
    compile(f.read_text(),str(f),'exec')
print('校验通过')
