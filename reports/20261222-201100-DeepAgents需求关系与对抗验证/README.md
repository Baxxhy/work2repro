# Deep Agents 需求关系与对抗验证

本轮从 2026-12-22 20:11:00 北京时间开始。主协议见 design.json。experiment_config.json 是继承的基础配置，里面的旧名称、起始时间、分组和顺序不代表本轮。Seed_B1 是重新生成并要求实际执行的初稿。Review 是同一初稿的普通复审。D1 在复审前提供需求场景及可运行文件，D2 只提供针对初稿的错配回放证据，Full 同时提供两者并可在修改后自行重放。不是从零生成四次，也不使用旧答案。旧队列没有恢复。

## 为什么这样接入

沿用前次 [源码阅读记录](../20261222-142212-MiniSWE双基准五组配对/) 中的工程经验。[ADI](https://arxiv.org/abs/2604.24212) 将动态分析接入现有 Agent。本轮保留官方 create_deep_agent、文件和执行工具，新增分析可通过容器命令调用。[AdverTest](https://github.com/jmueducn/AdverTest) 启发我们让攻击接受实际执行检验。本轮改动测试进程中单次调用的答案，生产仓库不改。[AgentExecutor](https://github.com/iCSawyer/AgentExecutor) 对可执行上下文的处理启发独立读者进仓库验证对象构造。InsightPro 检索未提供可直接支撑本任务效果的证据，借鉴点以原文和实际仓库为准。

## 实现与边界

- deepagents_base/main.py 与 review.py 直接调用官方 Deep Agents。模型使用空工具的 Codex app-server 通道，工具调用交给 Deep Agents 解析执行。后端统一断网、非 root、只读生产树，编译缓存使用单容器临时卷。SG 读参考实现，TE 读 Base。评测才使用隐藏版本。
- blind.py 先独立提议，reader.py 在没有生成测试的独立容器中检查并完善这个提议。relations.py 对每个输入执行真实调用，按由需求推导的 Python 判断函数计算每行能否接受其他行的答案。判定为未知时不报告问题。无需强制转成公式。引文匹配仅记录。对照输入、判断函数和引用都是待核验的模型假设。
- bridge.py 处理测试入口差异。probe.py 在隔离环境中按被调函数身份匹配，建立插桩初稿对照，再逐次替换答案，用原生断言检查。运行时仍会先执行真实调用，保留副作用，所以只对返回和异常有解释力。数据结构可能只满足一个属性。替换失败、对象不可复制、调用未匹配或判断不明都不能推断测试好坏。架构没有规定删用例、强制改测试或拦截提交。D2 复用同一独立提议，不向复审者提供场景计划。Full 可用 audit_again.py 重放。执行顺序、输入短表示及调用编号用于匹配，不能证明对象语义相等。不同进程对象地址、断言重写及状态变化会影响回放。原生未插桩测试独立计分。
- 读者与复审者有相同模型及源码权限，盲隔仅指读者看不到初稿。该设置无法排除同模型同源误解或参考实现影响。四组采用同样的默认复审预算，额外分析开销不等。每题每组仅一次，分组顺序随机，模型随机性未消除。本轮为开发样本。即使多检出也需审查具体变化以及独立复现。
- scripts 中涉及任务协议的部分仅为准备、输入、运行、交付和评测。研发时先用仅签名的提议做无评分试运行，见 pilot。发现执行覆盖不足后，统一让读者进仓库，允许省略空关键字参数，并把引文匹配改为记录项。在任何隐藏评分前冻结。正式四组均使用同一版提议。

## 在已获许可的实验服务器复现

在空目录复制本归档，按服务器原有部署准备 .private/input.json、runtime.json、bin、已禁用模型内置工具的 model.json、.deps、基准镜像和数据。原始资产与登录信息不公开。需要已配置的 Codex 模型访问和 Docker 服务。env.sh 指定环境路径，requirements.txt 记录原服务版本。仅在新的隔离目录运行，不覆盖原始数据。实际版本以 design.json、method.sha256 为准。

```bash
python -m venv .venv
source env.sh
python -m pip install -r requirements.txt
mkdir -p .cache
python workspace.py
python loadtest.py
python toy.py
python deepagents_base/main.py Seed_B1
python blind.py
python reader.py
python probe.py Seed_B1
bash pipeline.sh
python mechanisms.py
python integrity.py
python verify.py
```

pipeline.sh 用 batch.py 跳过已完成会话。中断的非空会话需先核对原始日志，不能擅自重采样。scoring.py 对完全相同的测试字节复用同一题同一版本的执行，校验所有初稿并落盘 suite_hashes.json 后才评分。verify.py 只依赖公开表，可在归档目录单独验证配对。内部分析脚本需完整运行目录。

## 服务器索引

4x3090 的 /root/Baxxhy/work2/diagnostics/20261222-201100-DeepAgents需求关系与对抗验证/ 下，.laws 和 .reader 保存独立建议及工具轨迹，.runs/组名/题号 下有 prompt.txt、calls、events.jsonl、exec、draft.py、final.py 和 done.json，.probes/组名/题号 有原始回放和 result.json，.scores/组名/题号.json 为隐藏评分。pilot 保留最早试运行。公开版本仅含经核查的脚本、摘要和摘要哈希。
