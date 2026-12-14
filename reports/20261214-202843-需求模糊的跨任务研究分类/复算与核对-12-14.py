"""在本目录运行 python3 复算与核对-12-14.py --write 重新生成派生文件。默认只检查。"""
from collections import Counter
from pathlib import Path
from itertools import product
from urllib.parse import urlsplit,unquote
import csv, hashlib, json, re, sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "evidence"
WRITE = sys.argv[1:] == ['--write']
assert __debug__, "请勿启用优化模式"
assert WRITE or not sys.argv[1:]

def emit(name, data):
    p = ROOT / name
    if WRITE:
        p.write_text(data, encoding='utf8')
    else:
        assert p.read_text(encoding='utf8') == data, name

def table(p):
    with p.open(encoding='utf8', newline='') as h:
        return list(csv.DictReader(h,delimiter='\t' if p.suffix=='.tsv' else ','))

def counts(seq):
    c = Counter(seq)
    n = sum(c.values())
    return {k: {'数量':v,'分母':n,'比例':f'{v/n:.1%}'} for k,v in c.items()}

papers=table(ROOT/'逐篇取证与分类-12-14.tsv')
assert [p['编号'] for p in papers]==[f'{i:02}' for i in range(1,21)]
assert all(len(p)==14 and all(v and v.strip() for v in p.values()) for p in papers)
assert len({p['链接'] for p in papers})==20
stats={k:counts(p[k] for p in papers) for k in ('任务','主要问题','验证对象')}
assert len(stats['任务'])==11
assert [x['数量'] for x in stats['任务'].values()]==[3,3,2,1,1,1,3,1,2,2,1]
assert {k:v['数量'] for k,v in stats['验证对象'].items()}=={
  '执行或交付':8,'人评或选择':7,'诊断或解释':3,'估点误差':1,'观察':1}
cards=['# 逐篇证据与待验证的问题','',
       '北京时间 2026-12-14。编号对应[取证表](逐篇取证与分类-12-14.tsv)。原文结果均由作者报告。每项的最后两行是本轮推断和可做的对照。','']
for p in papers:
    cards.extend([f"## {p['编号']}　{p['工作']} · {p['任务']}",'',
        f"[{p['题名']}]({p['链接']})",'',
        f"取证位置为{p['取证位置']}。本轮归为「{p['主要问题']}」，主要验证「{p['验证对象']}」。",'',
        '|条目|具体内容|','|---|---|'])
    for k in ('样本和项目','处理办法','原文结果','原文条件或局限','本轮判断','最小对照'):
        cards.append(f'|{k}|{p[k]}|')
    cards.append('')
emit('逐篇方法与证据-12-14.md','\n'.join(cards))
# 论文 01 的四格互斥统计，取自表 I 与正文。无原始逐条标注，不推算与追问记录的交集。
assert all(v in papers[0]['原文结果'] for v in ('仅歧义 12','仅缺项 12','两者兼有 10','都无 16','39/50'))
a,b,ab,other=12,12,10,16
assert a+b+ab+other==50
stats['公开功能请求文献表I复算']={'歧义含共现':a+ab,'缺项含共现':b+ab,'至少一项':a+b+ab,'分母':50}
# 逐题可见性仅针对每题一个选定的目标，不代表全部单元。
swe=table(DATA/'swe_clar.tsv')
assert sorted(t['task'] for t in swe)==[f'SWECLAR-{i:03}' for i in range(1,101)]
assert all(t['benchmark_visibility']=='hidden' and t['target_ru'] and
   re.fullmatch('[0-9a-f]{64}',t['request_sha256']) for t in swe)
assert sum(int(t['units_in_task']) for t in swe)==512
assert Counter(t['source_visibility'] for t in swe)=={'hidden':88,'visible':12}
stats['SWE-Clar每题一个目标']={k:counts(t[k] for t in swe) for k in ('source_visibility','benchmark_visibility')}
stats['SWE-Clar各题单元数']=counts(t['units_in_task'] for t in swe)
# 复核两个公共工单。每条标记是一次状态组合，不能按多个独立工单计算。
z=json.loads((DATA/'zipcode.json').read_text())
letters={v[0] for v in z['断言字面量和行号'].values()}
assert letters=={'e.g.'} and z['讨论中选定']=='e.g.'
ztable=[]
for a,b in product(('Format','e.g.'),repeat=2):
    t=next(t for t in z['四种标签组合'] if (t['地址页标签'],t['银行页标签'])==(a,b))
    initial=a==b
    later=initial and a==z['讨论中选定']
    test=all('e.g.' in x for x in (a,b))
    assert t['首发需求允许']==initial and t['两条原断言接受']==test
    ztable.append([a,b,initial,later,test])
assert len(z['四种标签组合'])==4
assert [sum(int(t[i]) for t in ztable) for i in (2,3,4)]==[2,1,1]
assert sum(t[2]!=t[4] for t in ztable)==1 and all(t[3]==t[4] for t in ztable)
stats['Expensify两页标签']={'列':['地址','银行','首帖','决定后','两个断言'],'逐格':ztable}
baskets={}
for v in ('before','after'):
    rows=table(DATA/('baskets_'+v+'.csv'))
    seen=set()
    result={False:[],True:[]}
    for t in rows:
        state=tuple({'True':True,'False':False}[t[k]] for k in ('open','saved','guest'))
        active,saved,guest=state
        seen.add(state)
        expected={'active':{**({'owned':2} if active else {}),**({'guest':3} if guest else {})},
            'saved':{'saved':4} if saved else {},'saved_status':'Saved' if saved else None}
        assert expected==json.loads(t['oracle'])
        passed=expected==json.loads(t['actual'])
        assert str(passed)==t['oracle_pass']
        result[saved].append(passed)
    assert len(rows)==len(seen)==8
    baskets[v]={'无保存车':sum(result[False]),'有保存车':sum(result[True])}
    assert baskets[v]=={'无保存车':4,'有保存车':4 if v=='after' else 0}
stats['购物车每组4个状态的通过数']=baskets
stats['输入SHA256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
    for p in sorted(DATA.iterdir())+[ROOT/'逐篇取证与分类-12-14.tsv']}
emit('统计复算-12-14.json',json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
links=set()
relative=0
for p in ROOT.glob('*.md'):
    for href in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        u=urlsplit(href)
        if u.scheme:
            assert u.scheme=='https' and u.hostname and not u.username and not u.password,href
            links.add(href)
        else:
            q=(ROOT/unquote(u.path)).resolve()
            assert ROOT in q.parents and q.is_file(),href
            relative+=1
assert all(p['链接'] in links for p in papers)
print('核对通过。20 项研究、11 类任务、100 个目标单元、2 个工单、4 组标签、8 个状态各两个版本。')
print(f'逐篇表与证据卡一致。相对链接 {relative} 处，外部 https 链接 {len(links)} 个。仅检查路径、格式和覆盖。')
