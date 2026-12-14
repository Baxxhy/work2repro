"""离线核对证据和文档。不会发起网络请求。"""
import csv
from collections import Counter
import json
import re
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def table(name):
    with (ROOT/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def source(name):
    return json.loads((ROOT/name).read_text())


def main():
    index=source('输入/对齐记录-12-14.json')
    pairs=source('输入/候选公式-12-14.json')
    proof=source('逻辑见证-12-14.json')
    cases=table('逐条诊断-12-14.csv')
    texts=table('原文定位与变量使用-12-14.csv')
    assert len(index)==len(cases)==len({r['规格ID'] for r in cases})==100
    assert len({r['规格ID'].rsplit('_',1)[0] for r in cases})==30
    assert len(texts)==len(pairs)==len(proof)==23
    assert set(pairs)==set(proof)=={r['规格ID'] for r in texts}=={r['key'] for r in index if r['difference']=='1'}
    assert len({int(r['源文件行号']) for r in texts})==23
    assert [sum(bool(t[field]) for t in texts) for field in ('事实前未出现','加事实后未出现')]==[7,3]
    assert next(t['sha256'] for t in table('输入/来源校验-12-14.csv') if t['文件']=='公式摘录.json')==hashlib.sha256((ROOT/'输入/候选公式-12-14.json').read_bytes()).hexdigest()
    for r,c in zip(index,cases):
        assert (r['key'],r['baseline'],r['trial'],r['direct_group'])==(c['规格ID'],c['直出'],c['行为差异版'],c['直出排查项'])
        if r['difference']=='1':
            for label,title in [('事实前','事实前'),('加事实后','加事实后')]:
                hit=proof[r['key']][label]
                assert hit['关系']==c[title+'共同域'] and bool(hit['有空缺的候选'])==bool(int(c[title+'空缺']))
    assert sum(r['baseline']=='-' for r in index)==47
    assert sum(r['test_hash_checked'] for r in index)==60
    assert Counter(r['tier'] for r in index)==dict(single=43,fallback=28,equiv=6,open=10,evidence=7,internal=5,converged=1)
    assert len(table('定向对照-12-14.csv'))==15
    projects=table('项目分布-12-14.csv')
    assert len(projects)==14 and projects[-1]['项目']=='合计'
    assert list(map(int,list(projects[-1].values())[1:]))==[100,40,35,23,5,13,8,10,5,24,4,8,5,0]
    for k,v in list(projects[-1].items())[1:]:
        assert sum(int(p[k]) for p in projects[:-1])==int(v)
    print('100 条对齐，13 个项目，30 个实例，60 条失败记录可核对哈希。')
    print('23 对候选、10 条未决、5 条互斥。项目分项、前后记录、见证与 15 行定向对照校验通过。')
    files=sorted(p for p in ROOT.rglob('*') if p.is_file())
    assert len(list((ROOT/'论文').glob('*.md')))==8
    assert all(p.suffix in ('.py','.md','.csv','.txt','.json') and not p.is_symlink() for p in files)
    links=[]
    external=set()
    for p in files:
        content=p.read_text(encoding='utf-8-sig')
        if p.suffix=='.md':
            for ref in re.findall(r'\]\(([^)]+)\)',content):
                if ref.startswith('https://'):
                    external.add(ref.partition('#')[0])
                else:
                    dest=(p.parent/ref.split('#')[0]).resolve()
                    assert dest.is_relative_to(ROOT) and dest.is_file(), (p,ref)
                    links.append(ref)
        if p.suffix=='.json':
            json.loads(content)
        for pattern in [r'gh[pousr]_[0-9a-zA-Z]{30,}',r'github_pat_[0-9a-zA-Z_]{32,}',
                        r'sk-[0-9A-Za-z_-]{20,}',r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
                        r'https?://[^/\s@]+:[^/\s@]+@',r'AKIA[A-Z0-9]{16}',r'\b(?:10|192\.168)\.\d{1,3}\.\d{1,3}(?:\.\d{1,3})?\b']:
            assert not re.search(pattern,content), (p,pattern)
    print('相对链接',len(links),'个均存在，HTTPS 外部地址去片段后',len(external),'个。外网状态不由此脚本验证。')
    print('归档类型、JSON 解析、常见敏感凭据模式扫描通过。')


if __name__=='__main__':
    main()
