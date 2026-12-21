# 区分输入的三组同预算实验

见[区分输入对照报告](区分输入对照报告-12-22.md)与[生成前约定](实验约定-12-22.md)。本目录独立于早期系统，基于 2026-12-21 23:34:52 的新原型。以下命令在本目录执行。

## 离线复算

Python 3.13.9，依赖见 requirements.txt。以下操作不调用模型，不需要仓库或容器。建议在副本中运行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash verify.sh
```

[输入方案](输入方案-12-22.json)记录各请求的提示摘要、耗时、求解规则、选项和三份源码哈希。[冻结测试](冻结测试-12-22.json)是实际提交的套件。只复算主表可运行 `python3 results.py` 以及 `python3 analysis.py`，无需安装 Z3。原始输出摘要用于对比同一输入的两次观测，只保留哈希和结构化结果。初次冻结清单的 check.py 对应初次核验-12-22.txt，当前核验按管线冻结清单执行。公开输入摘要只在有本地基准的情况下复核。

## 从新需求生成

安装 Codex CLI 并配置 gpt-6-luna 后执行下列命令，SG 工厂格式加 --sg。输出位于 .runs/demo/，每道新需求会触发六次物理请求。不要在宿主机直接运行模型生成的代码。

```bash
python generate.py req.txt --entry 'pkg/api.py:convert' --signature 'convert(value, mode=None)' --name demo
```

## 需要本地基准和镜像的运行

须在干净副本运行，主机与 4x3090 都使用 unix:///run/mutate-docker.sock，DockerRootDir 为 /root/lby-docker。需要本地 TestExplora Lite 的数据文件、归档、依赖目录、testexplora-runtime:py311 以及远端 SpecGuardBench 镜像和数据，路径见 prepare.sh。需 jq、git、SSH 和可用的 Python six 1.17.0。归档不分发这些资源、模型会话或基准源码。

```bash
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
export B=/root/Baxxhy/work2/benchmarks/testexplora-local
export Z="$PWD/.venv/bin/python"
python -m pip install six==1.17.0
bash prepare.sh
sha256sum -c 公开输入摘要-12-22.txt
cp "$(python -c 'import six;print(six.__file__)')" .deps/six.py
bash start_score.sh
python restore_env.py
python build_dependencies.py
cp .cache/restored/*.json .scores/
python results.py --collect
python analysis.py
python grid_replay.py
python grid_summary.py --collect
```

若需重新生成，用单独的空输出目录复制代码、配置和冻结清单。在 prepare.sh 之后、start_score.sh 之前依次执行 `python plan.py .cache/input.json 12`、`python transport.py`、`bash freeze.sh`、`python export_cases.py`。build.py 不允许覆盖不同内容的冻结测试、输入方案或 .cache/locked.json。重新生成有随机性，应以本轮冻结文件复核本轮数字。恢复依赖和完整候选回放属于评分与诊断步骤，不参与生成。
