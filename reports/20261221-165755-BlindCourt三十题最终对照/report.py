from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json
D=Path(__file__).resolve().parent
stats=json.loads((D/'指标汇总-12-21.json').read_text())
sg,te,sub=[stats[k] for k in ['SG','TE','TE_without_repair']]
a,b='self','agent'
names=['common',a,b]
def row(z,key,name):
    return '|'+name+'|'+'|'.join(str(z[arm+'_'+key]) for arm in names)+'|'
def summary(z):
    return f"两组严格达标逐题比较，BlindCourt 独赢 {z['agent_wins']} 题，Codex 自审独赢 {z['self_wins']} 题，平局 {15-z['agent_wins']-z['self_wins']} 题。相对共同初稿，BlindCourt 新增 {z['agent_rescued']} 题，丢失 {z['agent_lost']} 题。Codex 自审新增 {z['self_rescued']} 题，丢失 {z['self_lost']} 题。"
def unchanged(z):
    return f"BlindCourt 交付与初稿逐字节相同的有 {z['agent_same']}/15 题，至少一条可判定探针的有 {z['triggered']}/15 题，终验告警 {z['flags']} 条，按同一见证确认有效修订的有 {z['effective_revision']}/15 题。"
now=datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%F %T')
msg=f"""# BlindCourt 与 Codex 自审的 30 题配对对照

北京时间 2026-12-21 16:57:55 开始核对，{now} 完成。原评测当日 16:25 左右启动，16:56:52 结束时 29 题有成绩。经一次共同初稿语法修正，现有 30/30 份三方配对评分。涉及 28 个仓库。SG 15 题来自 13 个仓库，TE 15 题来自 15 个仓库。

## SpecGuardBench

|计数，分母 15 题|初稿|Codex 自审|BlindCourt|
|---|---:|---:|---:|
{row(sg,'strict','严格达标')}
{row(sg,'clean','正确版全通过')}
{row(sg,'false_positive','误报')}
{row(sg,'miss','未检出目标变体')}
|不满足评测条件|{15-sg['common_eligible']}|{15-sg['self_eligible']}|{15-sg['agent_eligible']}|

严格达标要求正确版通过、目标变体失败且其他变体不受影响。误报指可评测且正确版失败；漏检指可评测且目标变体未失败。两组均只有 Pydantic S21 和 Sphinx S24 严格达标，两题初稿已通过。Hatch S45 上自审误报，BlindCourt 正确版通过却没有检出目标变体。

{summary(sg)}{unchanged(sg)}

## TestExplora Lite

|计数，任务分母 15 题|初稿|Codex 自审|BlindCourt|
|---|---:|---:|---:|
{row(te,'strict','Clean Flip')}
{row(te,'hit','Any Flip')}
{row(te,'clean','Head 全过')}
{row(te,'f2p','F2P 用例数')}
{row(te,'kept','初稿同名 F2P 保留数')}

Any Flip 要求至少一条用例从 Base 失败变为 Head 通过。Clean Flip 还要求 Head 所有用例都通过。按测试节点名匹配原有翻转，改名可能低估保留，保留同名也不保证语义不变。

{summary(te)}{unchanged(te)}

ElectricityMaps 0488-000 的初稿用临时目录构造 GeoJSON 文件。BlindCourt 保留原稿的六条翻转。Codex 自审改成读取仓库数据等检查，最终没有翻转。pybaseball 0675-001 的两条翻转被 BlindCourt 保留，但 Head 仍不干净。可见保留命中和整题转正需要分开统计。

## 调用量与证据限制

共享初稿用了 {sg['common_calls']+te['common_calls']} 次请求。只比较修订，SG 的 Codex 自审和 BlindCourt 各为 {sg['self_calls']} 和 {sg['agent_calls']} 次，TE 各为 {te['self_calls']} 和 {te['agent_calls']} 次。两组同用 gpt-6-luna，修订上限均为每题 8 次。实际调用次数和 token 量没有配平。自审组执行一次自审流程，SG 可以额外发起探索。两组都可以看到允许的运行结果与仓库片段。该对照只衡量同一初稿之后的不同修订流程，不代表不受限的独立 Codex 全流程成绩。

MoviePy 0729-002 的共享初稿第 69 行用了逻辑符号 ∧，解析器在分组前报错。按 [补跑脚本](resume.py) 只把该运算符换为 Python 的 and，未重新生成初稿，沿用冻结脚本与评分器。去掉这题，TE 的 Clean Flip 依次为 {sub['common_strict']}/14、{sub['self_strict']}/14、{sub['agent_strict']}/14，Any Flip 依次为 {sub['common_hit']}/14、{sub['self_hit']}/14、{sub['agent_hit']}/14。

样本量小，不能据此断言稳定优势或形式化验证的独立贡献。只复用本地实验资料，本轮没有新增 InsightPro 或外部论文检索。复核时运行 python3 -B verify_results.py。归档含去除源码及对话的 [配对评分](配对评分-12-21.json)、[逐题明细](三十题逐题对比-12-21.csv)、[汇总](指标汇总-12-21.json) 及 [前轮冻结脚本清单](正式对照冻结-12-21.txt)。初稿、生成测试和完整运行环境保留在本地。汇总按已保存的评测结果生成，未重新执行其他 29 题。前轮 [实验驱动与代码快照](https://github.com/Baxxhy/work2repro/tree/b4bdf200e9da3597a59f1d8eee0ca5e4dba1a0f5/reports/20261221-160944-BlindCourt源码检索与复杂见证)。
"""
(D/'三十题最终对照报告-12-21.md').write_text(msg)
