"""从本机 Tait 实验重新提取任务级对照。只读取现有文件。"""
from pathlib import Path as P
from collections import Counter, defaultdict
import json, csv, hashlib, re
def j(p):
    return json.loads(p.read_text())
def write(name,rows):
    with open(name,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,lineterminator='\n',fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def patch(p):
    return {x['instance_id']:hashlib.sha256(x['model_patch'].encode()).hexdigest() for x in j(p/'official_predictions.json')}
def state(d,i):
    for k in ['resolved','unresolved','error']:
        if i in d[k+'_ids']:return k
    return ''
def trace(p,i):
    return p/'official_workspace/logs/run_evaluation'/p.parent.name/'gold_before'/i
def err(p,i):
    text=''
    for k in ('gold_before','gold_initial','gold'):
        f=trace(p,i).parent.parent/k/i/'run_instance.log'
        if f.exists():
            text+=f.read_text(errors='replace')
    if 'IndexError: list index out of range' in text and 'parse_log_pytest_v2' in text:return 'pytest_parser_IndexError'
    if 'UnicodeDecodeError' in text:return 'UnicodeDecodeError'
    if 'BuildImageError' in text and '128' in text:return 'image_build_128'
    return 'other'
def pytestbad(p,i):
    if not i.startswith('pytest-dev'):return ''
    f=trace(p,i)/'test_output.txt'
    return int(b'actual pytest-0.1.dev1' in f.read_bytes()) if f.is_file() else ''
def size(p,i):
    f=trace(p,i)/'test_output.txt'
    return f.stat().st_size if f.is_file() else ''
base=P.home()/'Baxxhy/BugReproduce/brt6'
runs=base/'results/runs'
t=runs/'gpt54mini_tdd449_wo_delta_hints_flex_r5'
s=runs/'gpt54mini_swt276_wo_delta_hints_flex_r6'
grade=j(t/'partial_results.json')['grades']
old=t/'waves/tdd449_local_20261217_210536/evaluation'
new=t/'waves/tdd449_fix_reeval_124/evaluation'
m=j(old/'official_report.json')
n=j(next((new/'official_workspace').glob('*.json')))
newpatch=patch(new)
done={}
for file in sorted((t/'waves').glob('tdd449_local_*/evaluation/official_report.json'),key=lambda f:f.stat().st_mtime):
    data=j(file)
    h=patch(file.parent)
    print(file.parts[-3],len(h),data['error_instances'])
    for i in data['submitted_ids']:
        record=(file.parent,state(data,i),h[i])
        if i not in done or record[1]!='error':
            done[i]=record
rows=[]
for i in sorted(grade):
    p,x,h=done.get(i,(None,'',''))
    fix=i in newpatch
    init=state(m,i)
    row=dict(id=i,batch420=init,exception=err(old,i) if init=='error' else '',
             prior_wave=p.parent.name if p else '',prior=x,prior_sha=h,
             rebuild=state(n,i),rebuild_sha=newpatch.get(i,''),final=int(grade[i]),
             old_pytest_01=pytestbad(p,i) if p and fix else '',new_pytest_01=pytestbad(new,i) if fix else '',
             prior_bytes=size(p,i) if p and fix else '',rebuild_bytes=size(new,i) if fix else '')
    rows.append(row)
write('TDD本机重评.csv',rows)
print('TDD',len(grade),sum(grade.values()),len(done),Counter(x['exception'] for x in rows),Counter((x['prior'],x['rebuild'],x['prior_sha']==x['rebuild_sha']) for x in rows if x['rebuild']))
print('分组',Counter((x['id'].split('__')[0],x['prior'],x['rebuild']) for x in rows if x['rebuild']))
print('与总表不一致',[(x['id'],x['prior'],x['rebuild']) for x in rows if ((x['rebuild'] or x['prior'])=='resolved')!=x['final']][:14])
ev=s/'evaluation'
rep=j(ev/'official_report.json')
audit=j(ev/'runtime_audit_summary.json')
pred=ev/'official_workspace/run_instance_swt_logs'
swt={x['instance_id'] for x in j(base/'Tait/data/swt/official.json')}
tags=defaultdict(set)
for fp in pred.glob('*/*/*/environment_fingerprint.json'):
    if fp.parent.name in swt:
        tags[fp.parent.name].add(j(fp)['configured_image'])
assert all(len(t)==1 for t in tags.values())
json.dump({i:next(iter(t)) for i,t in tags.items()},open('.cache/actual.json','w'))
alerts=defaultdict(list)
for a in audit['environment_failures']:
    p=ev/'official_workspace'/a['path']
    parts=P(a['path']).parts
    control=parts[1].startswith('base_')
    i=parts[2] if control else p.parent.name
    if i not in swt:continue
    text=(p.parent/'test_output.txt').read_text(errors='replace') if (p.parent/'test_output.txt').exists() else ''
    m1=re.search(r"ImportError: cannot import name ['\"](\w+)['\"] from ['\"]([\w.]+)",text)
    f=p.parent/'model_patch.diff'
    match=False
    if m1 and f.exists():
        match=any(line.startswith('+') and 'import ' in line and m1[1] in line and m1[2] in line for line in f.read_text(errors='replace').splitlines())
    alerts[i].append((parts[1] if control else parts[2].split('__')[0],a['reason'],match,'No module named' in text and 'test_brt_' in text and any('No module named' in z and 'test_brt_' in z for z in text.splitlines())))
rows=[]
for i in sorted(swt):
    entries=alerts[i]
    rows.append(dict(id=i,resolved=int(i in rep['resolved_ids']),error=int(i in rep['error_ids']),submitted=int(i in j(s/'evaluation_scope.json')['evaluated_ids']),alerts=len(entries),states='|'.join(x[0] for x in entries),same_added_import=sum(x[2] for x in entries),missing_test_brt=sum(x[3] for x in entries)))
write('SWT本机告警.csv',rows)
print('SWT',len(tags),audit['audited_states'],audit['environment_failure_count'],sum(len(x) for x in alerts.values()),Counter((bool(x['alerts']),x['resolved']) for x in rows),sum(x['same_added_import']>0 for x in rows))
