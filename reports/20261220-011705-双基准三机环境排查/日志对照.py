"""不重跑测试，只移除原日志中 git show 与后续 git diff 的回显，再交由相同解析函数处理。"""
from pathlib import Path as P
import ast,csv,json,re
from collections import Counter
from enum import Enum
base=P.home()/'Baxxhy/BugReproduce/brt6'
waves=base/'results/runs/gpt54mini_tdd449_wo_delta_hints_flex_r5/waves'
harness=base/'Tait/vendor/TDD-Bench-Verified/tddbench/harness'
# 仅读取本次已核对的三个定义，避开评测器启动逻辑及依赖。
def loaddef(file,names):
    tree=ast.parse((harness/file).read_text())
    body=[x for x in tree.body if isinstance(x,(ast.FunctionDef,ast.ClassDef)) and x.name in names]
    assert len(body)==len(names)
    exec(compile(ast.Module(body=body,type_ignores=[]),file,'exec'),globals())
loaddef('constants.py',{'TestStatus'})
loaddef('log_parsers.py',{'parse_log_sympy','parse_log_pytest_v2'})
def symgrade(a,b):
    fail={'FAILED','ERROR'}
    return int(bool(fail & set(a.values())) and 'PASSED' in b.values() and not fail & set(b.values()))
def cut(f):
    if not f.exists():return None,None
    s=f.read_bytes()
    start=s.find(b'+ git show\n')
    end=s.find(b'+ source /opt/miniconda3/bin/activate',start+11)
    if start<0 or end<0:return None,None
    return s[start:end],(s[:start]+s[end:]).decode('utf8')
def parse(s,fn):
    if any(x in s for x in ('>>>>> Patch Apply Failed','>>>>> Reset Failed','>>>>> Tests Errored','>>>>> Tests Timed Out','Failed to reset task environment')) or 'applied patch' not in s.lower():
        return {}
    return fn(s.split('>>>>> Applied Patch (pred)')[-1])
rows=[]
for row in csv.DictReader(open('TDD本机重评.csv')):
    i=row['id']
    sym=i.startswith('sympy')
    if not sym and not i.startswith('astropy'):continue
    w=row['prior_wave'] if sym else 'tdd449_local_20261217_210536'
    p=waves/w/'evaluation/official_workspace/logs/run_evaluation'/w
    x={'id':i,'wave':w,'prior':row['prior'] if sym else row['batch420'],'final':row['final'],'removed_before':0,'removed_after':0,'noise_before':0,'noise_after':0,'after_cut':'unknown','same_as_rebuild':''}
    if sym:
        a=json.loads((p/'gold'/i/'report.json').read_text())[i]
        assert symgrade(a['test_before_patch'],a['test_after_patch'])==int(a['resolved'])
        parsed=[]
        for state,k in [('gold_before','before'),('gold','after')]:
            noise,s=cut(p/state/i/'test_output.txt')
            if noise is None:break
            x['removed_'+k]=len(noise)
            b=parse(s,parse_log_sympy)
            orig=a['test_'+k+'_patch']
            x['noise_'+k]=sum(v=='FAILED' and name not in b and name.encode() in noise for name,v in orig.items())
            parsed.append(b)
        if len(parsed)==2:
            x['after_cut']=symgrade(*parsed)
            x['same_as_rebuild']=int(str(x['after_cut'])==row['final'])
    else:
        noise,s=cut(p/'gold_before'/i/'test_output.txt')
        if noise is not None:
            x['removed_before']=len(noise)
            candidates=re.findall(rb'(?m)^\S*(?:FAILED|PASSED|ERROR|SKIPPED)$',noise)
            for z in candidates:
                try:parse_log_pytest_v2(z.decode())
                except IndexError:x['noise_before']+=1
            try:x['after_cut']='parsed' if parse(s,parse_log_pytest_v2) else 'empty'
            except IndexError:x['after_cut']='IndexError'
    rows.append(x)
with open('日志离线对照.csv','w') as f:
    w=csv.DictWriter(f,lineterminator='\n',fieldnames=rows[0])
    w.writeheader()
    w.writerows(rows)
print(Counter((x['id'].split('__')[0],x['prior'],x['after_cut'],x['final'],x['noise_after']>0,x['noise_before']>0) for x in rows))
