"""从冻结输出复算，入口见说明文档。仅用标准库，不改写原始结果。"""
import csv,json,re,hashlib,statistics as st,sys,tarfile
from pathlib import Path
from collections import Counter as C, defaultdict
D=Path(__file__).resolve().parent
W=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else D.parents[1]
def src(s):return next((W/'diagnostics').glob(s+'-*'))
def j(f):return json.loads(f.read_text())
def jl(f):return [json.loads(t) for t in f.open() if t.strip()]
def csvrows(f):return list(csv.DictReader(f.open()))
def idx(rows,k='instance_id'):
    d={r[k]:r for r in rows}
    assert len(d)==len(rows)
    return d
def write(name,rows):
    with (D/(name+'.csv')).open('w') as f:
        out=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
def hashed(text):return hashlib.sha256(text.encode()).hexdigest()
def pct(x,n):return round(x/n*100,2) if n else None
def counts(rows,k):return dict(C(r[k] for r in rows).most_common())
A=src('20261117-162415')
B=src('20261127-020738')
E=src('20261126-140902')
P=W/'publication/work2repro'
S=E/'预测快照'
Z=P/'results/test-generation-20261114'
files=[next(A.glob('TSB分类*.json')),next(A.glob('全部执行*.csv')),Z/'reports/tsb-per-task.csv',S/'final-instances.jsonl',S/'final-lineage.json',S/'final-pass-at-1.json',S/'predictions.jsonl',S/'生成原件.tar.gz',*sorted((B/'执行记录').glob('*.jsonl')),*sorted((E/'本机评分').glob('*/instances.jsonl'))]
write('来源校验',[dict(file=str(f.relative_to(W)),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in files])
ts=idx(csvrows(files[2]))
tr=idx(j(files[0]))
assert ts.keys()==tr.keys() and len(ts)==165
sym={(t['instance_id'],t['test_name']):t for t in csvrows(files[1]) if t['benchmark']=='testsuitebench'}
trows=[]; tprojects=[]
for k,q in sorted(ts.items()):
    trials=tr[k]['top_keys']['ground_truth_trials']
    assert len(trials)==3
    g=defaultdict(list)
    for trial in trials:
        for name,v in idx(trial['test_results'],'name').items():g[name].append(v)
    assert len(g)==int(q['n_test_functions'])
    local=[]
    for name,events in sorted(g.items()):
        assert len(events)==3
        statuses=[t['status'] for t in events]
        bad=[i for i,s in enumerate(statuses) if s not in ('passed','skipped')]
        status='失败' if bad else ('跳过' if 'skipped' in statuses else '有效')
        cause=signal=loc=event_sha=''
        if bad:
            t=sym[k,name]
            assert t['failed_trials']==';'.join(str(i+1) for i in bad)
            cause=t['diagnostic_category']
            info=events[bad[0]]['extra']
            trace=info.get('text','') or ''
            msg=info.get('message','') or trace
            event_sha=hashed(msg)
            frames=re.findall(r'(?m)^([a-zA-Z0-9_./-]+\.py:\d+): ',trace)
            if frames:loc=frames[-1].split('/')[-1]
            lines=re.findall(r'(?m)^>\s*(.*)',trace)
            line=lines[-1] if lines else ''
            # 只标记可观察的断言位置和比较对象，不将其等同于自然语言歧义。
            if cause=='断言与参考结果不一致':
                match=re.search(r'\bassert \(?(-?\d+) (==|!=) (-?\d+)\b',msg)
                if (match and re.search(r'where '+re.escape(match[1])+r' = [^\n]+\.returncode\b',msg)
                    and ((match[1]==match[3])==(match[2]=='!='))):
                    signal='退出码比较不符'
                elif re.search(r'\b(?:fullmatch|match|search|findall)\b',msg+' '+line):
                    signal='模式匹配'
                elif re.search(r'\.(?:stdout|stderr)\b',line) or re.search(r'\.(?:stdout|stderr)\b',msg):
                    signal='标准流比较'
                elif re.search(r'\.returncode\b',line):signal='断言行含退出码'
                elif re.search(r'assert \(?b?[\'"]',msg):signal='其他文本或字节比较'
                else:signal='其他断言'
            elif '/workspace/exact-output/' in msg:signal='exact-output 资源路径'
        safe_name=re.sub(r'\[.*',lambda m:'[sha256-'+hashed(m[0])[:20]+']',name,flags=re.S)
        row=dict(task=k,test=safe_name,group=re.sub(r'\[.*','',name),runs='/'.join(statuses),status=status,fail_runs=len(bad),symptom=cause,signal=signal,frame=loc,message_sha256=event_sha)
        local.append(row);trows.append(row)
    valid=sum(x['status']=='有效' for x in local)
    assert abs(valid/len(local)-float(q['validity_rate']))<1e-7
    tprojects.append(dict(task=k,total=len(local),valid=valid,fail=sum(x['status']=='失败' for x in local),skip=sum(x['status']=='跳过' for x in local),assert_fail=sum(x['symptom']=='断言与参考结果不一致' for x in local),all3_fail=sum(x['fail_runs']==3 for x in local),mutants=int(q['n_mutants']),killed=int(q['n_mutants_killed']),validity=float(q['validity_rate']),mutation=float(q['mutation_score'])))
assert len({(x['task'],x['test']) for x in trows})==6028
write('套件逐测试项',trows);write('套件逐项目',tprojects)
fails=[r for r in trows if r['status']=='失败']
assert len(fails)==len(sym)==1224
print('TSB',counts(trows,'status'),counts(fails,'fail_runs'),counts(fails,'signal'))
print('projects',sum(x['fail']>0 for x in tprojects),sum(x['valid']==0 for x in tprojects),sum(x['assert_fail']>0 for x in tprojects))
print('mutants',sum(x['mutants'] for x in tprojects),sum(x['killed'] for x in tprojects),st.mean(x['mutation'] for x in tprojects),st.mean(x['validity'] for x in tprojects))
print('zero',[(x['task'],x['fail']) for x in tprojects if not x['valid']])
print('rank',[(x['task'],x['fail'],x['assert_fail']) for x in sorted(tprojects,key=lambda x:-x['fail'])[:8]])
print('collapse',len(set((x['task'],x['group']) for x in fails)))
for key in sorted(set(x['signal'] for x in fails)):
    print(key,len(set(r['task'] for r in fails if r['signal']==key)))
print('cases',[(r['task'],r['frame'],r['signal']) for r in fails if r['task'].startswith(('abis','ajeetdsouza'))])
# Req2Test 同一个 ID 只能有一份最终预测，评分机的重复记录只用于一致性检查。
lin=j(S/'final-lineage.json')
pred=idx(jl(S/'predictions.jsonl'))
remote=idx(jl(S/'final-instances.jsonl'))
local=idx([x for f in sorted((E/'本机评分').glob('*/instances.jsonl')) for x in jl(f)])
log=idx([x for f in sorted((B/'执行记录').glob('*.jsonl')) for x in jl(f)],'item_id')
protocol=j(S/'final-pass-at-1.json')['population_exclusions']
assert len(lin)==2051 and lin.keys()==pred.keys()==log.keys()==local.keys()==remote.keys()
with tarfile.open(S/'生成原件.tar.gz') as tar:
    wanted={v["source"].split("/runs/")[-1] for v in lin.values()}
    originals={f.name:json.loads(tar.extractfile(f).read()) for f in tar if f.isfile() and f.name in wanted}
    for k,v in lin.items():
        path=v['source'].split('/runs/')[-1]
        source=originals[path]
        assert source['instance_id']==k and source['files']==pred[k]['files']
def runtime(s):
    # first matched pattern, other cases are left open
    rules=[
      ('外部请求失败',r'^stream failed: .*Post |dial tcp:'),
      ('步骤定义冲突或参数绑定',r'ambiguous (match|step)|^step .*already defined|func expected more arguments|block takes .* regexp|can not find a matching value for an argument|cucumberexception:.*(?:argument|parameter|arity)'),
      ('路径约定错误',r'URI should not start with a slash'),
      ('服务或会话未就绪',r'no (?:LLM|model) configured|session store unavailable|session not found|non-existent service|administrator API authentication failed|unexpected port: 0|service or alias has been removed|SubjectUnauthorizedException'),
      ('空值或空对象',r'nullpointerexception|illegalnullargumentexception|nonetype|nil pointer|on null\b|cannot be null|can.t be null|other than null|^plan=<nil>'),
      ('调用或类型不兼容',r'undefined method|undefined function|undefined constant|uninitialized constant|has no attribute|unexpected keyword|missing .* required positional|type error|deprecated:|^fatal error: class|no such method|argument.*must be of type|must be RGBColor|only True or False|cannot unmarshal|warning: (?:object|array to string|trying to access)|^notice:|cannot infer type|could not convert php|invalid argument|no route matches|^unsupported attachment|^java.lang.IllegalArgumentException: Input byte|^type object'),
      ('页面元素或定位表达式',r'unable to find|can.t find mapping|invalid expression|expected to find (?:visible )?css'),
      ('数据或状态前提',r'validation failed|duplicate (entry|key)|uniqueviolation|integrityconstraint|sqlstate|sql syntax|unknown column|storage list|no locale|no style with name|already contains style|must exist|does not exist|was not found|was not created|not installed|no installed language|could not (create|find)|could not be found|property .*is empty|^name is empty|cannot build shop context|invalid .*id |^invalid (?:carrier|shipping)|KapuaIllegalArgumentException|KapuaIllegalStateException|Error during Persistence Operation|Shipping method has not been found|^language .*fixture|no fresh turn|undefined array key|path cannot be empty'),
      ('结果比较不符',r'assertion(?:failed)?error|assert failed|failed asserting|^expected\b|^response expected|mismatch|did not |does not (?:end|contain|describe)|should (?:be|have|belong)|, want |not applied to|unexpected discounted|^real state is |is not (?:the paragraph|in the document)|^rgb.*expected|^font.*expected|^column widths are |^profile .*has module permissions|^index .*did not|^read tool absent|^scenario expects|^server .*absent from|^MCP server|^no task of kind|^stream .*not contain|^UI log|^SSE response lacks|^reply request|^listing does not|^model called|^reap result|^transcript did not')
    ]
    for cat,rule in rules:
        if re.search(rule,s,re.I):return cat
    return '其他运行错误待核'
def detail(x):
    o=x['outcome'];tail=' '.join((x.get('stdout_tail') or '').split())
    index=str(x.get('index_errors') or {})
    if o=='failed':
        steps=[s for s in x['per_step'] if s['result']=='failed']
        assert len(steps)==1
        return runtime(' '.join(steps[0]['error'].split()))
    if o=='container_error':
        if 'Cannot autowire service' in tail:return '服务无法自动装配'
        if 'CheckExceptionOnInvalidReferenceBehaviorPass' in tail:return '服务引用检查报错'
        if 'TableNode or PystringNode' in tail:return '步骤参数类型'
        if 'Invalid service' in tail:return '无效服务'
        return '容器或装配日志不完整'
    if o=='parse_or_compile_error':
        if 'method getService in interface KapuaServiceLoader' in index:return 'getService 调用签名错误'
        if 'incompatible types' in index:return '编译类型不兼容'
        if 'cannot find symbol' in index:return '编译符号缺失'
        if 'unreported exception' in index:return '未处理受检异常'
        if 'unsupported corpus Run receiver shape' in tail:return 'Go 入口结构不支持'
        return '其他编译或解析'
    if o=='no_scenario_ran':
        if 'explicit Options' in tail:return '缺少显式 Options'
        if 'DuplicateStepDefinition' in tail:return '重复步骤定义'
        if 'Fatal error' in tail:return 'PHP 启动错误'
        return '场景未启动待核'
    return {'passed':'通过','no_files_returned':'最终预测无文件','undefined_steps':'存在未绑定步骤','solution_error':'提交加载或执行异常','timeout':'超时'}[o]

rows=[]
for k,r in sorted(local.items()):
    x=log[k]; m=remote[k]
    assert x['outcome']==r['engine_outcome'] and (r['passed'],r['exclusion'])==(m['passed'],m['exclusion'])
    reason=protocol.get(k) or r['exclusion'] or ''
    files=pred[k]['files']
    if not reason:
        assert sorted(f['content'] for f in files)==sorted(f['code'] for f in x['produced_files'])
        assert (not files)==(x['outcome']=='no_files_returned')
    batch='补跑' if 'recovery313' in lin[k]['source'] else '原批次'
    o=x['outcome'];steps=x.get('per_step') or []
    fe=next((s for s in steps if s.get('result')=='failed'),{})
    first=steps.index(fe)+1 if fe else ''
    evidence=fe.get('error') or x.get('index_errors') or x.get('stdout_tail') or x.get('metadata')
    rows.append(dict(task=k,project=r['project'],batch=batch,excluded=reason,passed=int(r['passed']),files=len(files),outcome=o,remote_outcome=m['engine_outcome'],detail=detail(x) if not reason else '排除',failed_step=first,skips=sum(s['result']=='skipped' for s in steps),undefined=sum(s['result']=='undefined' for s in steps),source_sha256=hashed(json.dumps(files,sort_keys=True)),evidence_sha256=hashed(str(evidence))))
write('需求逐任务',rows)
u=[r for r in rows if not r['excluded']]
assert len(u)==2036 and sum(x['passed'] for x in u)==573
f=[r for r in u if not r['passed']]
rt=[r for r in f if r['outcome']=='failed']
projects=[]
for p in sorted({r['project'] for r in u})+['合计']:
    part=[r for r in u if r['project']==p or p=='合计']
    n=len(part);passed=sum(r['passed'] for r in part); c=C(r['outcome'] for r in part)
    projects.append(dict(project=p,n=n,passed=passed,nonpass=n-passed,failure_pct=pct(n-passed,n),**{k:c[k] for k in counts(f,'outcome')}))
write('需求逐项目',projects)
write('需求失败明细汇总',[dict(outcome=o,detail=d,n=n,pct_fail=pct(n,len(f)),pct_scored=pct(n,len(u)),projects=len(set(r['project'] for r in f if r['outcome']==o and r['detail']==d))) for (o,d),n in C((r['outcome'],r['detail']) for r in f).most_common()])
print('batches',C((r['batch'],bool(r['excluded']),r['passed']) for r in rows))
print('different',[(r['task'],r['remote_outcome'],r['outcome']) for r in rows if r['outcome']!=r['remote_outcome']])
print(counts(rows,'excluded'),counts(u,'outcome'))
print('runtime',counts(rt,'detail'),sum(r['failed_step']==1 for r in rt),sum(bool(r['skips']) for r in rt),sum(r['skips'] for r in rt))

print('rest',counts([r for r in f if r not in rt],'detail'))
print('macro',st.mean(p['passed']/p['n'] for p in projects[:-1]))

# 两个最小对照，只对归档值重算谓词，不运行生成代码。
import ast
check=[]
k='abishekvashok__cmatrix.5c082c6'
spec=P/'data/test-generation-20261114/testsuitebench-specifications'/k/'spec.md'
test=Z/'testsuitebench/tasks'/k/'generated/test_executable.py'
assert 'compiled HH:MM:SS, Mon DD YYYY' in spec.read_text()
for trial_no,trial in enumerate(tr[k]['top_keys']['ground_truth_trials'],1):
    for t in trial['test_results']:
        if 'test_version_shape_and_precedence' not in t['name']:continue
        msg=t['extra'].get('message','')
        if 'function fullmatch' not in msg:continue
        regex,actual=ast.literal_eval(msg.split('>',1)[1].splitlines()[0])
        assert regex in test.read_text()
        fixed=regex.replace(r'[A-Z][a-z]{2} +\d{1,2} \d{2}:\d{2}:\d{2} \d{4}',r'\d{2}:\d{2}:\d{2}, [A-Z][a-z]{2} [ \d]\d \d{4}')
        assert not re.fullmatch(regex,actual) and re.fullmatch(fixed,actual)
        assert not re.fullmatch(fixed,actual.replace('CMatrix version 2.0','CMatrix version 3.0'))
        check.append(dict(task=k,trial=trial_no,case=t['name'],before=0,after=1,changed_version_accepted=0))
assert len(check)==12 and len(set(x['case'] for x in check))==4
write('时间戳断言对照',check)
ex=log['python-docx/features/txt-parfmt-props.feature:89']
s=next(s for s in ex['per_step'] if s['result']=='failed')
assert 'assert actual == wanted' in str(ex['produced_files'])
match=re.fullmatch(r'expected line_spacing ([\d.]+), got ([\d.]+)',s['error'])
expected,actual=map(float,match.groups())
assert expected!=actual and round(actual,4)!=expected and abs(actual-expected)<0.0001
print('precision',expected,actual,round(actual,4),abs(actual-expected))
print('checked',len(check))
