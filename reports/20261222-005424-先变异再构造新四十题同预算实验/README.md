# 先变异再构造的输入实验

开始于北京时间 2026-12-22 00:54:24。详见[四十题报告](先求条件再造输入对照报告-12-22.md)、[预先约定](实验约定-12-22.md)和[逐题主表](逐题三组-12-22.csv)。三个实现共用评分程序，不包含早期测试修订或选例机制。

## 独立复核

本次在 Python 3.13.9、z3-solver 5.5.0.0 下运行。建议在副本中操作。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash verify.sh
```

无需联网或外部数据即可从[冻结的版本观测](版本与观测-12-22.json)复算主表，系统 Python 直接执行 `python3 results.py` 即可。完整复核需要已安装 Z3。脚本验证代码和交付摘要、样本交集、单测、形式化充分性、逐例读值和任务级统计。模型生成的测试只作为 JSON 数据读取，勿在宿主机上直接执行。

## 在新需求上使用

配置 gpt-6-luna 对应的 Codex CLI 后执行以下命令。默认生成 TE 风格的测试，附加 --sg 切换为 SG 的工厂接口。新需求需要独立的新目录名称。

```bash
.venv/bin/python generate.py req.txt --entry 'pkg/api.py:convert' --signature 'convert(value, mode=None)' --name demo
```

输出在 .runs/demo。plan.py 负责直接方案、需求变异、原规则和错误预测以及共享的测试执行代码。separate.py 解出原预测与错误预测分歧的条件，再逐个去掉无关条件。construct.py 只把输入事实及要求送给构造器，build.py 组装三份测试。两组相同的条件使用同一构造回复。没有候选值表。

## 双基准重复运行

依赖本地 TestExplora Lite 的原始描述、源码存档、安装依赖目录、testexplora-runtime:py311 和远端 4x3090 的 SpecGuardBench Lite、预装镜像、SSH 及 jq。固定 Docker 服务 unix:///run/mutate-docker.sock 和 /root/lby-docker，不会拉取镜像。数据路径见 prepare.sh，测试镜像映射见 sg_catalog.json。请只在单独副本运行，保留本次交付。

```bash
export DOCKER_HOST=unix:///run/mutate-docker.sock
unset DOCKER_CONTEXT
export B=/root/Baxxhy/work2/benchmarks/testexplora-local
export Z="$PWD/.venv/bin/python"
"$Z" -m pip install six==1.17.0
bash prepare.sh
sha256sum -c 公开输入摘要-12-22.txt
cp "$("$Z" -c 'import six;print(six.__file__)')" .deps/six.py
bash start_score.sh
"$Z" diagnose.py
"$Z" changed.py
"$Z" compare.py
python3 evidence.py
```

若需从零重新生成，单独复制源代码、配置文件和生成、求解、管线冻结清单，不复制前次输出、隐藏目录及交付清单。在 prepare.sh 后、start_score.sh 前执行下面的命令。新的模型回复并不保证重现每个字节。

```bash
python3 plan.py 16 > .cache/plan.log
"$Z" stream.py 10 > .cache/make.log
bash freeze.sh
```

本轮按任务并行启动这两个阶段，所有输入构造均等待对应的方案和求解完成。build.py 遇到明确记录的缺失回复保留空交付并记账，不自动追问。冻结结果内含生成代码、请求哈希及耗时、完整的语义命题与条件、各版本用例状态及观测哈希。外部数据、镜像、原始模型会话及凭据不随包分发。
