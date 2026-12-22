> 暂停快照。请先看 [暂停快照-12-22.md](暂停快照-12-22.md)。本轮尚未生成最终报告，下面的完整流程仅供后续复现。

# Deep Agents 基础能力强化与失败机理分析

北京时间 2026-12-22。4x3090 原始目录 /root/Baxxhy/work2/diagnostics/20261222-182624-DeepAgents基础能力强化与失败机理分析。模型服务、数据、Docker 镜像和原始轨迹限授权用户在实验机访问。默认 Deep Agents 0.7.54。仅有模型通信与文件操作的适配，不使用其他 Agent 主循环。延用上一轮已经核对的 InsightPro 检索与框架版本资料，本轮不新增论文、模型或研究基线。基准协议见上一轮 SOURCE_STUDY.md 和 ARCHITECTURE.md。未对不同 Agent 框架排名。

## 复现

以下命令面向同一台实验机的新目录。原始实验版本 e685c8a1606aafc6b0fb8333d59f6cfbd5719cb7。要求已授权的 0.179.0 app-server 登录、已有只读基准和私有模型目录。使用 .venv 的原环境，另机可按 requirements.txt 新建 Python 3.12 环境，需提前配齐授权数据和路径。只挂载当前题仓库和通用依赖到 Docker。运行前确认归档源码与 freeze.sha256 一致。不要在原目录重建任务。

```bash
export O=/root/Baxxhy/work2/diagnostics/20261222-170310-DeepAgents原生基础能力双基准实验
export X="$PWD"
ln -s "$O/.venv" .venv
ln -s "$O/.deps" .deps
mkdir -p .private .cache
for n in input.json runtime.json model.json bin demo;do ln -s "$O/.private/$n" .private/$n;done
source env.sh
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
python regression.py
python deepagents_base/check.py > check.log
python backend_test.py
bash smoke3.sh
python smokecheck3.py
bash run.sh
bash offline.sh
python history.py
python evidence.py
python brief.py B2
```

run.sh 校验冒烟的通道关联和退出状态，批次入口 batch.py 对每题每组各起一个独立进程，10 个并发槽。同题首组按清单位置循环，后两组顺序轮转。上一轮和本轮执行条件按 manifest.json、env.sh、experiment_config.json 和 suffix.json 核对。重启 python -u batch.py 会跳过 done.json，若已开始通信而未生成终止记录会显式拒绝覆盖。单项基础设施失败应先保留现场。模型通信最多进行三次协议传输，错误不视作正常回答，方法失败不重试。上轮分数、测试与评估脚本不提供给模型。原始记录多于一份时不择优。

正式阶段结束后，delivery.sha256 锁定每份提示、初稿、终稿、完成状态，才依次启动三个独立评分过程。offline.sh 可以和 run.sh 并行启动，自行等待冻结和分数。report.py 复算评分及行为，examples.py 检索只读环境，observe.py 只重放漏检样本，oracle.py 单用例重放。生产任务从未读入诊断脚本的分析输出。评分过程对同题初终稿完全相同的内容去重。上游 Deep Agents 和基准只按本地既有版本调用，未重新分发它们。

## 证据地址

实验机 .runs/组名/任务ID/ 下有 prompt.txt、workspace.json、isolation.json、calls/序号/{request.json,rpc.log,events.jsonl,result.json,transport.json}、events.jsonl、messages.json、exec/序号/{event.json,test.py}、draft.py、final.py、done.json 和清理回执。通信成功和失败日志会有不同字段。查看 .scores/组名/任务ID.json 的 results.draft 和 results.final 可复核每个版本。Previous 指向上轮 .runs/complete 和 .scores/complete。个人授权、生产源码、原始模型对话、未脱敏测试、原始错误栈与基准补丁不发布。

.evidence/组名/任务ID/ 包含初终稿 diff 与命令运行序列。 .evidence/组名.json 串联单题需求、源码、读文件、断言、版本结果、工具执行和结束消息。.examples、.isolated 和 .trace 保存独立分析的定位记录。sample.txt 第 1 行对应分析脚本的零基索引 0。status.py 只读状态。复算统计应使用 results.csv、testcase_results.csv、paired_comparison.csv 和 draft_final_comparison.csv，不可把未交付任务剔除。
