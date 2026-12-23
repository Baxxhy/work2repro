# SpecTrace 与原生 Codex 同题比较

北京时间 2026-12-23 09:04 开始，09:06:15 完成复算。10 个项目各 1 题，按相同实例号与规格号配对。仅比较 Gold-Ref，复用历史记录，没有重新采样。

|系统|忠实检出|检出|误报|边覆盖率|
|---|---:|---:|---:|---:|
|原生 Codex|5/10|5/10|1/10|81.15%|
|最新 SpecTrace|3/10|6/10|3/10|51.59%|

[逐题结果](paired.csv)中，两者都忠实检出 Pydantic、mypy、scikit-learn。只有原生 Codex 忠实检出 MLflow 和 Sphinx。前者被 SpecTrace 漏掉，后者在正确实现也失败。SpecTrace 单独忠实检出 0 题。其余 5 题双方均未达标。双方边覆盖只取共同有值的 9 题，SymPy 缺测。误报合并正确实现与合法对照触发。

原生结果来自[12 月 8 日源码可见运行](../20261208-234127-可见与隐藏最终对照/可见与隐藏最终对照-12-08.md)的[逐题表](../20261214-103831-隐藏实现直接生成失败归因/逐题核验.csv)中 v_ 列。实验机 visible-matched-20261208-220559/output/runs/2026-12-08__14-05-15__visible-matched-lite100 的 run_metadata.json 确认 gold、factory_oracle、control_arm_k=3。[边覆盖摘录](native-edge.csv)来自该运行官方 summary.json 的 metric_A.per_spec 中各题 edge_coverage_pct，按[固定题单](../20261223-024629-SpecTrace通用需求生成复测/lite10.tsv)顺序抄录。SpecTrace 来自[最新官方逐题结果](../20261223-024629-SpecTrace通用需求生成复测/tasks.csv)。使用 [compare.py](compare.py) 可复算[配对统计](validation.txt)。

两者均为 gpt-6-luna，历史 Codex CLI 0.167.2，SpecTrace 使用 0.179.0，工具、预算与生成时间不同。历史遮蔽组不能替代 Violating-Ref。第一版的普通 Agent 使用自建循环，并非原生 Codex。这批结果支持本次 Gold-Ref 的描述性比较，缺少同预算的独立复测和原生双模式成绩。
