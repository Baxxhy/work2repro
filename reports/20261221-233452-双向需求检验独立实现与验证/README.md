# 从需求生成可执行测试

本目录可独立复制。详见[双向需求检验报告](双向需求检验报告-12-21.md)和[实验约定](方案与验证约定-12-21.md)。

## 输入一段新需求

使用本机的 Python 3.13、已配置的 Codex CLI、gpt-6-luna 和指定的 Docker 服务。断言探针依赖预装镜像 `testexplora-runtime:py311`。需求文件写清包名、调用方式和期待的行为即可，不需要初始测试。请使用可发送给模型的资料。

```bash
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker || exit 1
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
printf '%s\n' 'Python 标准库 math.isqrt(n) 返回不超过非负整数 n 的平方根的最大整数。' > /tmp/requirement.txt
.venv/bin/python generate.py /tmp/requirement.txt --entry math.isqrt --signature 'isqrt(n)' --out .example
```

输出目录含初稿 `draft.py`、最终测试 `test_delivery.py`、正反例与判定 `audit.json`。换需求时换输出目录。默认输出 pytest，增加 `--sg` 可生成工厂接口。命令只质询判定函数，运行完整测试需要含目标依赖的隔离环境。生成代码未经人工审核，请勿在有凭据或写入权限的主机直接执行。

## 不调用模型复核

```bash
python3 verify.py
python3 report.py
.venv/bin/python -m unittest -v test_bridge
```

前两条只用 Python 标准库。前者核对测试内容、调用记录、评分与真实观测，后者按冻结结果重算逐题 CSV 和配对统计。单测依赖 Z3。冻结测试以 JSON 字符串保存，便于检查与复跑，读取不会执行。

## 重新跑基准

在空工作副本中使用原始数据、现成镜像、本机与 4x3090。只向远端发送自写的抽取或评分脚本、入口和生成的测试。环境还需 jq、ssh、git、six 1.17.0。各阶段依赖本目录的相对路径。

```bash
set -eu
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
export B=/root/Baxxhy/work2/benchmarks/testexplora-local
bash prepare.sh
cp "$(python3 -c 'import six; print(six.__file__)')" .deps/six.py
.venv/bin/python runner.py .cache/input.json 10
.venv/bin/python recover.py
python3 lock.py
python3 evaluate_te.py
python3 remote_score.py
python3 report.py --collect
python3 observe_pairs.py
python3 verify.py --export
.venv/bin/python replay.py
```

如只想复跑旧交付，跳过模型和 lock.py，将 `冻结测试-12-21.json` 复制到 `.cache/locked.json`，运行两项评分和观测回放，用 `verify.py` 检验已有汇总。原始需求、补丁、镜像、完整模型响应不随 Git 发布。生成哈希中的 public-input.json 对应本地 .cache/input.json。公开档案保留生成测试、规则、判定、版本结果、调用摘要。replay.py 仅在本地有模型缓存时使用，不再请求模型。模型重采样会有差异，请勿用新结果覆盖原始记录。

## 代码入口

- [bridge.py](bridge.py) 用 Z3 找两条规则发生分歧的观测值。
- [prompts.py](prompts.py) 和 [runner.py](runner.py) 实现独立提问、测试生成、判定和修订。[generate.py](generate.py) 封装单条需求调用。
- [evaluate_sg.py](evaluate_sg.py) 与 [evaluate_te.py](evaluate_te.py) 独立评分。[observe_pairs.py](observe_pairs.py) 只做评分后诊断。
