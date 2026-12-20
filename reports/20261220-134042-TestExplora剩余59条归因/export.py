"""From benchmarks/testexplora-local, assemble the exact archived 59 tasks without exporting raw logs."""
from pathlib import Path as P
import csv,hashlib,json,re,collections
from labels import labels
root=P(__file__).resolve().parent
def load(p):return json.loads(P(p).read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
old=root.parent/'20261220-055712-TestExplora补跑核验'/'任务核验-12-20.csv'
with old.open() as f: subset={a['task']:a for a in csv.DictReader(f) if a['status']=='other'}
assert set(subset)==set(labels) and len(labels)==59
detail=load('fix4/live/detail.json')
data=load('data.json')
res=load('fix4/live/all-retries.json')
outcomes=load('fix4/live/outcomes.json')['tasks']
rows=[]
for k,(label,why,retry) in sorted(labels.items()):
    idx=int(k[:4]);source=P('out')/k;tag=subset[k]
    prompt=(source/'prompt.txt').read_text()
    original=source/'test_generated.py'
    docs=json.loads(data[idx]['documentation'])
    assert data[idx]['repo']==tag['project']
    record=dict(task=k,project=tag['project'],primary=label,original_finding=why,retry_finding=retry,previous_blocker=tag['blocker'],docs_present=int(bool(docs)),diagnostic=tag['original_diagnostic'],base='',head='',head_pass='',method='',evidence_sha256='',test_sha256=digest(original),prompt_sha256=digest(source/'prompt.txt'))
    v=outcomes[k]
    if k not in res['excluded']:
        g=res['tasks'][k]['group']
        new=P('fix4/resampled' if g=='empty_docs' else f'fix4/{g}-resampled')/k
        assert (source/'prompt.txt').read_bytes()==(new/'prompt.txt').read_bytes()
        assert load(new/'outcome.json')['result'] not in ('scored','resampled_scored')
    if v['state']=='modified_only':
        d=P('fix4/cause59')/k
        if 'PackageNotFoundError' in (d/'audit.json').read_text():d=d.parent/'metadata'/k
        a=load(d/'audit.json')
        assert a['test_sha']==record['test_sha256']
        proof=d/'audit.json'
        if 'syntax_line' in a:
            record.update(method='原文编译',base='语法行'+str(a['syntax_line']),head='未执行')
        else:
            record.update(method='双版本独立回放',head_pass=a['head'].get('passed',''))
            for side in ('base','head'):
                e=a[side].get('error','')
                assert 'PackageNotFoundError' not in e and 'docker:' not in e
                record[side]=str(a[side]['cases'])+' 个用例' if not e else re.sub(r'\s*\(/[^)]*\)','',e.removeprefix('E   ')).split('https://')[0].strip()[:100]
                if 'errors.pydantic.dev' in e:
                    assert 'root_validator' in (d/(side+'.log')).read_text()
                    record[side]='Pydantic root_validator 冲突'
            assert not a['base']['cases']
        assert any(x['paired_cases'] for x in v['variants'])
    elif k in res['excluded']:
        proof=P(detail[k]['evidence'])
        record.update(method='仅原日志',base='环境信号',head='未验证')
    elif k.startswith('1425'):
        assert not docs
        record.update(method='空文档与回答核对',base='无测试',head='未执行')
        proof=new/'outcome.json'
    elif k=='0891-001':
        proof=P(detail[k]['evidence'])
        assert 'psutil._psaix' in prompt and 'psutil._pswindows' in prompt
        record.update(method='平台日志核对',base='缺少跨平台扩展',head='未验证')
    else:
        proof=P('fix4/partial-timeouts-v3')/k/'diagnostic.json'
        a=load(proof)
        assert digest(proof.parent/'replay'/k/'test_generated.py')==record['test_sha256']
        for side in ('base','head'):
            n=sum('timeout' in x.values() for x in a[side].values())
            record[side]=f'{n}/{len(a[side])} 超时'
        record['method']='原测试逐用例超时日志'
    record['evidence_sha256']=digest(proof)
    rows.append(record)
with (root/'逐条归因-12-20.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
