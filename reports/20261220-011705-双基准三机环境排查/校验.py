from pathlib import Path
import csv,re,json,runpy,hashlib
from collections import Counter
def rows(name):
    return list(csv.DictReader(open(name+'.csv')))
d=json.load(open('三机采样.json'))
t=rows('TDD本机重评')
s=rows('SWT本机告警')
m=rows('三机逐任务镜像')
e=rows('远端阻断')
l=rows('日志离线对照')
assert len(t)==len(set(x['id'] for x in t))==449 and sum(int(x['final']) for x in t)==272
assert Counter(x['exception'] for x in t if x['exception'])=={'pytest_parser_IndexError':18,'UnicodeDecodeError':1,'image_build_128':2}
assert sum(bool(x['batch420']) for x in t)==420
assert all((x['final']=='1')==((x['rebuild'] or x['prior'])=='resolved') for x in t)
r=[x for x in t if x['rebuild']]
assert len(r)==124 and all(x['prior_sha']==x['rebuild_sha'] and x['prior_sha'] for x in r)
assert sum(x['prior']=='resolved' for x in r)==15 and sum(x['final']=='1' for x in r)==56
assert Counter(x['id'].split('__')[0] for x in r if x['prior']!=x['rebuild'])=={'sympy':36,'pytest-dev':5}
assert sum(x['old_pytest_01']=='1' and x['new_pytest_01']=='0' for x in r)==16
print('TDD 449 项逐条吻合，124 份补丁一致，15 → 56。')
assert len(l)==85 and len({x['id'] for x in l})==85
assert all(x['after_cut']==x['final'] for x in l if x['id'].startswith('sympy'))
assert sum(x['after_cut']=='parsed' and int(x['noise_before'])>0 for x in l)==18
assert sum(x['after_cut']=='1' and x['prior']=='unresolved' and int(x['noise_after'])>0 for x in l)==36
print('日志对照',Counter((x['prior'],x['after_cut'],x['final']) for x in l))
assert len(s)==276 and sum(int(x['submitted']) for x in s)==275
assert (sum(int(x['alerts']) for x in s),sum(int(x['alerts'])>0 for x in s),sum(int(x['missing_test_brt']) for x in s))==(171,85,161)
assert sum(int(x['resolved']) for x in s if int(x['alerts']))==51
print('SWT Lite 171 个状态、85 个任务、其中 51 个成功。')
assert Counter(x['reason'] for x in e)==dict(git_reset_clean_120s=9,multiple_containers=8,github_ssl=4,image_missing=23,roman_wheel=11)
q=[x for x in e if x['host']=='qmx']
assert len(q)==34 and all(x['old_sha'] and x['old_sha']==x['retry_sha'] for x in q)
assert d['qmx']['model_calls']==0 and d['qmx']['initial_resolved']==157 and sum(int(x['resolved']) for x in q)==11
print('4x3090 生成阻断 21，QMX 34 份补丁一致，157 → 168。')
for name,counts in [('TDD',[449,449,449]),('Lite-local',[276,260,253]),('Lite-qmx',[253,276,253]),('Lite-3090',[253,253,276]),('Verified-3090',[86,86,433])]:
    a=[x for x in m if x['scope']==name]
    assert len(a)==len(set(x['id'] for x in a))==max(counts)
    assert [sum(bool(x[h]) for x in a) for h in ('local','qmx','4x3090')]==counts
    if name=='TDD':
        assert all(x['qmx_checked']=='1' and len({x[h] for h in ('local','qmx','4x3090')})==3 for x in a)
    print(name,counts)
check=runpy.run_path('开跑前检查.py')['compare']
a=[x for x in m if x['scope']=='Lite-local']
db={x['tag']:x['qmx'] for x in a if x['qmx']}
assert list(map(len,check(a,db,'qmx')))==[16,0,0]
assert list(map(len,check(a[:1],{a[0]['tag']:'other'},'local')))==[0,1,0]
assert list(map(len,check([{'id':'i','tag':'t','local':''}],{'t':'x'},'local')))==[0,0,1]
print('检查脚本已验证缺标签、ID 变化、无历史记录。')
for p in Path('.').glob('*'):
    if not p.is_file() or p.name.startswith('校验记录'):continue
    text=p.read_text()
    if p.suffix=='.md':
        for link in re.findall(r'\]\(([^)]+)\)',text):
            assert Path(link).exists() or link.startswith('校验记录'),link
    if p.suffix=='.py':compile(text,p.name,'exec')
    assert not re.search(r'(?:sk-[a-zA-Z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|https?://[^/\s:]+:[^/\s@]+@)',text),p
print('全部脚本编译、相对链接和凭据模式检查通过。')
z=rows('本机容器复用核对')
y=rows('本机SWT容器核对')
assert len(z)==449 and len(y)==276
old=[r for r in z if r['registry']=='TDD' and r['compare_tdd']=='different']
assert len(old)==101 and all(r['same_tag']==r['would_pass']==r['pre_rebuild']==r['rebuilt']=='1' and r['container_state']=='exited' and r['image_id']!=r['container_image'] for r in old)
assert Counter(r['id'].split('__')[0] for r in old)=={'sympy':59,'pytest-dev':13,'sphinx-doc':29}
assert len({r['id'] for r in old}&{r['id'] for r in t if r['rebuild'] and r['prior']!=r['rebuild']})==36
assert sum(r['compare_tdd']=='match' and r['registry']=='TDD' for r in z)==274
assert sum(r['registry']=='SWT' for r in y)==sum(r['compare_swt']=='match' and r['registry']=='SWT' for r in y)==204
print('本机补查通过。TDD 重建 124 项中 101 个旧容器符合复用条件。SWT 同基准登记 204 项均匹配。')
