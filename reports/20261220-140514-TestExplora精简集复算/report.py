from pathlib import Path as P
from datetime import datetime
from zoneinfo import ZoneInfo
import csv,json
d=P(__file__).parent
def data(name):return list(csv.DictReader((d/(name+'-12-20.csv')).open()))
groups={r['scope']:r for r in data('指标')}
x=groups['fixed']
first=groups['first_fixed']
entries=data('任务明细')
replayed=[r for r in entries if r['replay']]
failed=[r for r in entries if r['cases']=='0']
assert len(failed)==10
now=datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M:%S')
def row(label,r):
 return f"| {label} | {r['tasks']} | {r['passed']}/{r['cases']} | {float(r['HP']):.2f} | {r['detected']}/330 ({float(r['F2P']):.2f}) | {float(r['EC']):.2f} | {float(r['CFG']):.2f} | {float(r['Num']):.2f} |"
def diff(r):
 return '、'.join(f'{k} {float(r[k])-n:+.2f}' for k,n in zip(['HP','F2P','EC','CFG','Num'],[60.99,7.67,59.72,45.59,7.96]))
text=f"""# TestExplora Lite 黑盒实验复算与环境核验

北京时间 2026-12-20 14:05:14 开始，{now} 完成。复用全量实验和已定位的论文，复核 arXiv v2 原表、公式及本地脚本。此次为实验复算和排障，没有另行检索 InsightPro。

按仓库、PR 编号和测试标识逐一关联 2,389 条任务。附件 V1 的 267 条和 V2 的 250 条全部命中，无重复，合计 517 条、330 个 PR、163 个仓库。规模与[论文第 4 节](https://arxiv.org/pdf/2602.10471v2#page=6)相符。附件不含官方签名或逐条校验清单，仅凭规模无法确认成员与论文完全相同。

本次没有新增模型调用。沿用 Codex、gpt-6-luna、medium、黑盒模板、空工作目录及关闭 shell 的实验。输入为接口、文档与导入提示。全部入口可定位，voluptuous 的 0590-000 和 0590-001 文档为空，仍保留。首次生成经此前环境整理有 487 条配对，原输入下重试补回 17 条。6 条因早期代码围栏提取截断重新提取，已核对完整文本存在于原始模型输出。历史手改测试不计入。

## 复算结果

本轮后配对 {x['tasks']}/517（{100*int(x['tasks'])/517:.2f}%），覆盖 {x['prs']}/330 个 PR，其中 {x['complete']} 个 PR 全部任务有配对。以下四项比率按百分数展示。Num 为每条任务平均可计分用例数。

| 本地黑盒 | 配对任务 | Head 通过 | HP | F2P | EC | CFG | Num |
|---|---:|---:|---:|---:|---:|---:|---:|
{row('首轮，修复前',groups['first'])}
{row('含重试，修复前',groups['saved'])}
{row('首轮，修复后',first)}
{row('含重试，修复后',x)}

[作者表 3 右半栏 Black Box](https://arxiv.org/pdf/2602.10471v2#page=5)的对照如下。只比较直接生成，排除白盒和智能体。

| 作者模型 | HP | F2P | EC | CFG | Num |
|---|---:|---:|---:|---:|---:|
| Qwen3-Coder-30B | 54.38 | 2.30 | 49.98 | 42.21 | 13.40 |
| o3-mini | 58.37 | 5.58 | 56.43 | 44.64 | 8.39 |
| o4-mini | 56.97 | 3.74 | 59.44 | 46.29 | 10.82 |
| Gemini-2.5-pro | 58.74 | 2.60 | 53.24 | 44.91 | 12.89 |
| GPT-4o | 51.38 | 3.61 | 54.69 | 43.55 | 7.75 |
| GPT-5-mini | 60.99 | 7.67 | 59.72 | 45.59 | 7.96 |

与作者黑盒 F2P 最高的 GPT-5-mini 相比，修复后首轮差值为 {diff(first)}。含重试差值为 {diff(x)}。前四项单位为百分点，最后一项为用例。首轮更适合比较单次生成。执行环境、测试数量、缺失处理和评分脚本均有差异，差值无法直接归因于模型。

## 分母和可比性

- HP 按式 1 统计 Head 通过用例占有 pass/fail 记录用例的比例。只取同名配对的任务。沿用本地 JUnit 解析器，Head 另有 {x['errors']} 个 error 和 {x['skipped']} 个跳过或预期失败记录，未作为 pass/fail。Num 用同一用例数除以全部 517 条，限定已配对任务时为 {float(x['num_valid']):.2f}。收集失败文件无完整动态用例数，无法还原作者的全部生成用例分母。
- F2P 按式 2 对同一任务内同名用例配对，Base 失败且 Head 通过共 {x['flips']} 例，任一命中即计该 PR 一次，分母固定 330。正文第 4.1 节又讨论整套用例通过。若至少一个任务 Head 计分用例全过、无 error 且有翻转，得到 {x['strict_task_pr']}/330（{float(x['strict_task_pct']):.2f}%）。若整个 PR 全部任务有配对、Head 计分用例全过且无 error、至少一个用例翻转，得到 {x['strict_pr']}/330（{float(x['strict_pct']):.2f}%）。二者为敏感性分析。7.67% 也无法由整数除以 330 后直接四舍五入得到，未确认作者表格实际聚合方式。[公开代码版本](https://github.com/microsoft/TestExplora/tree/35d18757de472e8af61ca4d7cf3f4ff51f90ba2f)缺少可直接复现表 3 的完整聚合器，参见[评测入口讨论](https://github.com/microsoft/TestExplora/issues/5)。
- EC 和 CFG 参考式 3、4，以 PR 为单位合并本地保存的文件行号集合，先算每个 PR 比例再求宏平均。EC 使用入口 AST 范围内的可执行行，CFG 使用补丁新增侧的可执行行。采用既有覆盖修复记录前核对两版用例结果相同。原始评分只保存各任务自身目标或变更范围内的命中行，跨入口命中可能漏计。主表对无结果或无有效分母的 PR 记零，部分 PR 仅有可用任务的行集。有效分母宏平均另为 EC {float(x['ec_valid']):.2f}%（{x['ec_n']} PR）、CFG {float(x['cfg_valid']):.2f}%（{x['cfg_n']} PR）。这些本地实现细节与作者可能不同。

## 环境修复和剩余问题

本轮纳入 {len(replayed)} 条原测试的隔离回放，涉及 {len(set(r['repo'] for r in replayed))} 个仓库。其中 Taskiq 三条新配对，两个 PR 共 46 例，35 例 Head 通过。pytest 插件只在旧版 ScheduledTask 模块解析 Pydantic 依赖时选择随包提供的 pydantic.v1，收集结束检查新旧类各自的基类。测试、断言和仓库代码未改，属于额外兼容环境。其余回放在同名用例集合上比较，按预定修复项替换，无论分数升降。未联网执行模型测试。

| 任务 | 仓库 | Head 通过数变化 | 失败转通过数变化 |
|---|---|---:|---:|
"""
for r in replayed:
 text+=f"| {r['task']} | {r['repo']} | {r['before_passed']} → {r['passed']} | {r['before_f2p_cases']} → {r['f2p_cases']} |\n"
text+="""
环境核验见[逐条回放检查](回放检查-12-20.csv)。针对已评分任务中显式的环境错误，补装统计、绘图、图像、Django、Arrow、模板、静态检查和 SDK 依赖。Babel 只加载 2.16.0 同版语言数据，Tabula 使用 JDK 17，memory_profiler 0.30 使用 Python 3.10 和 ps。修复确实会改变检出。例如 Pingouin 的 0087-001 原有两个翻转消失，Taskiq 0457-000 新增两个。两组都保留。nbQA 的 1035-004 与 1035-007 在补齐 mypy 后，仍将 pytest 的配置路径 /dev/null 当成命令。测试未隔离进程参数，保留失败。未向模型测试开放网络，也未构造测试假设存在的示例 PDF。环境扫描依赖既有日志可见的错误，无法保证其余失败都与环境无关。

剩余 10 条分布在 10 个项目。按首次输出核对，dacite、tinydb、khal、datamodel-code-generator、solana-py 五条使用不存在的导入路径或符号。emoji 的 bytes 字面量不合法，python-bitcoinlib 漏导入 OP_3，requests-cache 和 gql 误用 pytest 保留参数 request，pywal 的 mock 指向不存在的属性。修复这些需要更改测试，故保留缺口。另有已评分任务中部分用例依赖外部服务、模型假设的本地文件或错误 mock，保留实际执行结果，不把每个失败都归咎于环境。

## 复核入口

[任务明细](任务明细-12-20.csv)、[逐 PR 分母与计数](逐PR-12-20.csv)、[四种口径](指标-12-20.csv)、[核验记录](核验记录-12-20.txt)。下载报告目录后执行 python3 verify.py 即可复核。source 表示原始历史来源，replay 表示这轮采用的复测目录。逐条 test_sha 为实际评分测试的 SHA-256，sha 为最终评分摘要。详细归因参见[此前 59 条诊断](../20261220-134042-TestExplora剩余59条归因/逐条归因-12-20.csv)。

本机从 benchmarks/testexplora-local 运行 extract.py，参数依次为压缩包和上轮任务核验 CSV。复测依赖既有镜像、fix4/engine4.py、本机仓库快照和旧依赖缓存。deps.py 安装隔离包，supplement.py 复用旧缓存补充 acstore、调整命令路径和取得 Babel 同版数据。PYTHONPATH=.:fix4 下运行 replay_taskiq.py、replay_packages.py 和 babel_data.py，LITE_REPLAY=second 用于挂载原依赖缓存后重跑 pillow 和 java 组，LITE_REPLAY=extra 运行 storage 和 slug 组，legacy.py 生成旧版 Python 环境下的 memory_profiler 分数。metrics.py 读取本机 lite517/saved.json 和独立复测文件，生成 lite517/merged.json 和报告表。原始日志、模型输出、附件及快照留在本机。
"""
(d/'精简集指标与环境修复-12-20.md').write_text(text)
