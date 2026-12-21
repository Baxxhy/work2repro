from aggregate import *
import datetime
rows=list(csv.DictReader(open('逐题效果-12-21.csv')))
sg=[x for x in rows if x['ds']=='SG'];te=[x for x in rows if x['ds']=='TE' and x['source']!='missing']
assert len(sg)==100 and len(te)==504 and not any(x['basis']=='pending' for x in te)
def stats(a):
 return collections.Counter((int(x['before']),int(x['strict'])) for x in a)
st=stats(te)
before=st[1,1]+st[1,0]; after=st[1,1]+st[0,1]
assert stats(sg)=={(0,0):74,(1,1):26} and after==50
assert len(rows)==len(q)==617
assert sum(int(x['alerts']) for x in sg+te)==0
assert sum(int(x['matched']) for x in sg+te if x['changed']=='1')==0
assert sum(int(x['strict']) for x in sg)==26
hashes=read(L/'sgdraft.json')
checks=[z.split() for z in P('SG输入核验-12-21.txt').read_text().splitlines()]
assert len(checks)==100 and all(hashlib.sha256(hashes[k].encode()).hexdigest()==h and flags==['1']*3 for k,h,*flags in checks)
gains=[x for x in te if x['delta']=='1']; losses=[x for x in te if x['delta']=='-1']
print('SG',stats(sg),'TE',st)
print('changes',[(x['id'],x['repo'],x['delta']) for x in gains+losses])
print('bases',collections.Counter(x['basis'] for x in te))
print('common',len([x for x in te if x['old_strict']]))
print('all',len(rows),'scored',len(sg+te))
P('双Lite实际效果-12-21.md').write_text(f"""# BlindCourt 双 Lite 实际效果

北京时间 2026-12-21 09:25:16 开始，{datetime.datetime.now():%Y-%m-%d %H:%M:%S} 完成。原轮 617 题完成 596 题。按冻结哈希补验 8 题后共 604/617（97.89%），174 个有结果的仓库。本次未重新调用模型或改写任何测试。科研 Auto 复用既有评测标准和历史记录，没有新增文献、基线方法或 InsightPro 检索。

## 同一份初稿经过修订后有什么变化

|基准|已评任务及仓库|初稿|最终|新增|丢失|
|---|---|---|---|---|---|
|SpecGuardBench Lite|100/100，13 个仓库|26/100|26/100|0|0|
|TestExplora Lite|504/517，161 个仓库|{before}/504（{before/504:.2%}）|50/504（9.92%）|{st[0,1]}|{st[1,0]}|

TE 保留 {st[1,1]}/{before}，净变化 {(after-before)*100/504:+.2f} 个百分点。另有 13 题无最终可评结果，其中 12 题在 Base 收集或准备阶段阻塞，1090-002 的依赖挂载校验未通过。按全部 517 题计最终严格成功 50/517（9.67%）。详见[任务表](逐题效果-12-21.csv)、[项目表](逐项目效果-12-21.csv)、[汇总](汇总-12-21.txt)。

- SG 625 个用例，正确版整套通过 87 题。正确版整套通过、目标变体有显式 AssertionError 且非目标均通过 26 题，来自 7 个项目，Seaborn 和 Pydantic 各 5 题。若把目标其他异常也看作信号，正确版整套通过且目标触发共 29 题。复用同模型遮蔽初稿，96 题文本未变，4 题重放初稿，均未改变严格结果。
- TE 2522 条用例，134 条失败转通过，分布在 82 题。213 题 Head 全通过，50 题同时至少有一个 Base 失败转 Head 通过，来自 34 个仓库，其中 uncertainty-toolbox 8 题、borgmatic 6 题、emoji 4 题。32/82 题有翻转但 Head 未全通过。跳过不算通过。
- TE 的初稿已使用需求分析结果。这项配对只检验后续准备修复、审查修订和隔离的合计效果，不能隔离需求分析贡献。412 题去除首尾空白后未变。92 道变动题中，14 题初稿准备失败，28 题 Base 没有失败，均不可能严格成功。其余 50 题按原 Base 记录和独立 Head 回放匹配节点，收集或配对不完整按未达标处理。原始冻结结果和初稿回放不同时执行，仍受非确定性影响。

## 逐题变化

|任务|项目|变化|准备修复|模型修订|隔离函数数|
|---|---|---|---|---|---|
"""+''.join(f"|{x['id']}|{x['repo']}|{x['delta']}|{x['setup']}|{x['refine']}|{x['quarantine']}|\n" for x in gains+losses)+"""
- 0394-001 修复 lingua-py 的构造调用。0340-008 去掉显式传 None 的错误比较并增加负例。1233-000 隔离三个异常测试，保留了能发现弃用警告差异的测试。
- 0339-004、0339-008、0340-003、0340-007 来自 uncertainty-toolbox。每题原本仅有一个失败转通过用例，检查无参数调用。文档明确规定无输入应抛 AssertionError，这些测试却被移出验收套件。例如 0339-004 的旧版抛 IndexError，新版满足预期。四个任务共享仓库，不能解释为四个独立项目复现。

## 历史直出和形式化机制

TE 新旧共同可评 499 题，严格成功从 34（6.81%）到 50（10.02%），新增 35，丢失 19，保留 15。包含失败转通过的题从 165 降到 82。用例从 6600 缩到 2505，生成提示、权限与运行环境也有差异。历史对照不能证明修订或求解器带来增益。

SG 历史官方 Sound 为 40/100，当前本地评测不能当作官方复跑。核对[初稿与补丁](SG输入核验-12-21.txt)时，100 份初稿哈希一致，遮蔽、正确、目标变体补丁逐项相同。历史有 11 道目标显式触发在当前本地回放中没有复现，另 3 道历史目标为非断言异常。11 道均未改写测试。具体执行差异尚未定位，不能把 40 与 26 的差当成退步。

SG 无通过内核的见证。TE 有 85/504 题通过内核筛选，9 题有匹配记录，共 13 次，均未产生过严或过弱告警，9 题测试均未改变。没有发现反例注入直接推动修订的证据。缺少等预算关闭求解器的对照，不能量化 Z3 独立效果。

## 复核

在归档目录设置 L 为原 20261221-014145-BlindCourt双Lite兼容与启动 的绝对路径。依赖本地冻结产物、既有两份历史逐题表与原评测机。replay.py sg 补跑 SG 和变动初稿，aggregate.py 汇总，headonly.py 仅补必要的 TE Head 结果，summary.py 生成明细与汇总，verify.py 检查计数。sgcompare.py 在原 SG 基准目录只读核对历史输入。回放使用原驱动、断网容器和指定 Docker 服务。归档不公开模型回答和原始仓库数据。
""")

