"""Build the draft catalogue from previously executed native trace evidence."""
from pathlib import Path
import csv,json
root=Path(__file__).resolve().parent

def locate(prefix,pattern):
    directory,=root.parent.glob(prefix+'*')
    path,=directory.glob(pattern)
    with path.open() as f:
        return [(r,path) for r in csv.DictReader(f)]
def row(prefix,pattern,criteria):
    item,=[(r,p) for r,p in locate(prefix,pattern) if all(r[k]==v for k,v in criteria.items())]
    return item[0]
def evidence(prefix,pattern):
    _,path=locate(prefix,pattern)[0]
    return '../'+str(path.relative_to(root.parent))
records=[]
def add(name,project,kind,spec,requirement,judge,witness,normal,violation,before,after,ref,runner):
    assert before!=after
    records.append(dict(id=name,project=project,kind=kind,spec=spec,requirement=requirement,independent_oracle=judge,witness=witness,compliant_version=normal,comparison_version=violation,compliant_output=after,comparison_output=before,native_evidence=ref,replay=runner,usage='diagnostic_only'))
r=row('20261206-195608','原生变体校准*.csv',{'case':'combined_ignore'})
assert r['expected']==r['normal']==r['official']
add('ripgrep-composed-ignore','ripgrep','constructed_interaction',
    'https://github.com/BurntSushi/ripgrep/releases/tag/15.0.0','Nested alternation and literal unclosed character class in ignored paths.',
    'Predefined file-set oracle and official 15.0.0 check.',
    r['ignore'],'15.0.0','15.0.0+disable_fallback_at_nested_depth',
    r['mutant'],r['normal'],evidence('20261206-195608','原生变体校准*.csv'),'../20261206-195608-跨轮组合回归隔离验证/score.py')
r=row('20261206-203007','全量回放*.csv',{'phase':'grid','path':'node_modules/.bin/x.txt'})
assert r['git']==r['after144']==r['before132'] and r['after132']==r['before144']
add('pathspec-reincluded-ancestor','python-pathspec','historical_regression',
    'https://github.com/cpburnz/python-pathspec/pull/144','The earlier directory exclusion cannot override later subtree reinclusion.',
    'Real Git porcelain status using an isolated working tree.',
    dict(path=r['path'],patterns=['.*','!**/node_modules/**']),'1f65b8d8d0b6e60ea74043ed5a8e01db1396f4dc','67f92eb506a735ec4956dd371c536703b7a18fb2',
    r['before144']=='True',r['after144']=='True',evidence('20261206-203007','全量回放*.csv'),'../20261206-203007-真实规则组合回归工具对照/score.py')
r=row('20261206-203429','control-原生结果*.csv',{'suite':'0','case':'10'})
assert json.loads(r['oracle'])==json.loads(r['2.0.0'])
add('pandas-dropna-observed','pandas','historical_regression',
    'https://pandas.pydata.org/pandas-docs/version/2.0/whatsnew/v1.5.1.html#behavior-of-groupby-with-categorical-groupers-gh48645',
    'Categorical groupby retains both absent categories and missing-key groups when configured.',
    'Independent integer group-sum and key-set model.',
    json.loads(r['input']),'2.0.0','1.5.0',json.loads(r['1.5.0']),json.loads(r['2.0.0']),
    evidence('20261206-203429','control-原生结果*.csv'),'../20261206-203429-数据分析库规则交互回放/replay.py')
rows=locate('20261206-202532','关键场景原生评分*.csv')
reg,=[r for r,_ in rows if r['binary']=='lost_schedule' and r['verifier']=='7' and r['origin']=='round-6' and r['status']=='fail']
assert len([r for r,_ in rows if r['binary']=='lost_schedule' and r['verifier']=='7' and r['origin']=='round-7' and r['status']=='success'])==19
r=row('20261206-202532','关键场景原生评分*.csv',{'binary':'round7','verifier':'7','case':reg['case']})
assert r['status']=='success'
add('jobforge-schedule-preservation','JobForge (EvoCode-Bench)','independent_behavior_control',
    'https://huggingface.co/datasets/UnipatAI/EvoCodeBench',
    'Adding critical must preserve schedule.',
    'Original round-7 authored schedule regression assertion.',
    'Three-job chain with one worker; expected first line makespan=3.','round7 oracle','round7 oracle with schedule dispatch omitted',
    'schedule regression fails','schedule regression passes',evidence('20261206-202532','关键场景原生评分*.csv'),
    '../20261206-202532-第二项目公开验收回放/replay.py')
if (root/'control-版本原生回放-12-06.csv').is_file():
    r=row('20261206-203830','control-版本原生回放*.csv',{'spec':'==2!1.0.0.0.*','candidate':'2!1.0'})
    assert r['oracle']==r['after712']
    add('packaging-epoch-padding','packaging','historical_regression',
        'https://peps.python.org/pep-0440/#version-matching','Wildcard prefix matching composes epoch equality and zero padding.',
        'Independent integer epoch and release-segment normalization.',
        dict(spec=r['spec'],candidate=r['candidate']),'c52d2b30465ace6d11f54c01b6ea30419a94b5ef','cc0c65cb43537491ba468da1ba9b9f49c932d9eb',
        r['before712']=='True',r['after712']=='True',evidence('20261206-203830','control-版本原生回放*.csv'),'packaging_replay.py')
for r in records:
    assert all((root/r[k]).resolve().is_file() for k in ('replay','native_evidence'))
(root/'需求链与版本见证-12-06.json').write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
print('Declared and trace-validated rows:',len(records))
