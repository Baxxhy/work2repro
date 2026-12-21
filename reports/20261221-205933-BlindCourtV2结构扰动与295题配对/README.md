# BlindCourt V2 同预算配对实验

[阶段性诊断](快照诊断-12-21.md)记录首个快照，独立于后续完整统计。运行 python3 -B verify_snapshot.py 复核快照，sha256sum -c 冻结清单-12-21.txt 核对冻结包。工作区在原环境使用 bash run.sh launch.py 断点续跑。cohort.json 固定主实验及消融顺序，生成与评分分别在 driver.py 和 score.py。所有模型输出仅限隔离容器执行。
