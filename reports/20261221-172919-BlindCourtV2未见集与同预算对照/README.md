# BlindCourt V2 开发归档

[中文说明](机制自检与数据重叠报告-12-21.md) · [逐题结果](内部机制逐题-12-21.csv) · [历史任务排除清单](excluded_dev_tasks.json) · [各仓库计数](任务分布-12-21.json)

Python 3.13 下运行 `python3 -B verify_results.py` 可离线核验归档。安装 blindcourt/requirements.txt 后运行 `python3 -B -m unittest discover -s blindcourt/tests -v`。当前快照不满足正式启动条件。

smoke_v1 和 smoke_v2 保存两轮内部试验时替换的模块，其他文件共用顶层脚本。每个版本部署时均以该版本 blindcourt/native.py 和 projection.py 为容器子程序。根目录 blindcourt 为最后的开发版，含复验后的盲审编号修复。旧版实现保存在工作区隐藏目录 .v1 和[既有归档](https://github.com/Baxxhy/work2repro/tree/b4bdf200e9da3597a59f1d8eee0ca5e4dba1a0f5/reports/20261221-160944-BlindCourt源码检索与复杂见证)。

## 工作区入口

- inventory.py 和 provenance.py 需历史诊断目录和本地 .public.json，仅核对历史 ID、来源、项目分布与配对资格。historical_pool.json 是复测候选顺序，未获批准，不等同于 cohort.json。
- 指定 Docker 接口为 unix:///run/mutate-docker.sock，两个运行端先核对 /root/lby-docker。deploy.sh 和 imports.py 用于 SG 环境，driver.py 为八题内部验证。日志、模型输出、仓库、容器镜像和未授权再分发的任务正文不发布。
- freeze.py 仅在机制达标时生成正式清单。launch.py 支持进程池、逐请求日志和断点恢复。正式入口需要已核准的 cohort.json、冻结清单、原始环境和模型授权，当前未开放。score.py 在同题各组输出锁定后才进入评分。summarize.py 生成逐题表、同名翻转保留率和配对精确二项检验。以上正式流程未实跑。
