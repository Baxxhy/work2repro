# DeepAgents-Base

北京时间 2026-12-22。在 4x3090 的 /root/Baxxhy/work2/diagnostics/20261222-170310-DeepAgents原生基础能力双基准实验 运行。先读 FINAL_REPORT.md、failure_analysis.md、SOURCE_STUDY.md 和 ARCHITECTURE.md。只使用官方 Deep Agents 图与默认限制。模型为 gpt-6-luna medium，十个并发会话。未启用外部追踪。

## 实验机复现

不要在有正式记录的目录覆盖运行。在独立副本中操作。Python 3.12、Docker、tmux、git、可执行 rg、已授权的模型目录和登录环境是前提。requirements.txt 来自运行环境。三份只读参考仓库的 commit 和 URL 见 SOURCE_STUDY.md。上游包按各自许可证安装，未重新分发源码。

```bash
python3.12 -m venv .venv
source env.sh
python -m pip install -r requirements.txt
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
mkdir -p .private/bin .private/demo .cache
cp "$M"/.cache/{input,env}.json .private/
ln -s "$M/.deps" .deps
cp "$(command -v rg)" .private/bin/rg
printf 'def twice(n):return n*2\n' > .private/demo/mathdemo.py
cp "$LUNA_CATALOG" .private/catalog
python deepagents_base/transport.py
python deepagents_base/images.py >.private/sg.jsonl
python deepagents_base/prepare.py
python deepagents_base/check.py >check.log
python deepagents_base/main.py fixture_rpc 0067-000
bash smoke.sh smoke7
python deepagents_base/grade.py smoke7
bash freeze.sh
python status.py formal
```

env.sh 指向本机已备好的 SG full_set、TE Base 归档与数据、40 题输入缓存和只读依赖。LUNA_CATALOG 指向有权使用的模型配置文件。跨机部署需同步合法数据与镜像，按 manifest.json 的提交、需求摘要和 sample.txt 顺序复核。镜像重建产生新 ID。运行前核查 .private/env.json 中每个 TE Base 根目录无 Git、依赖目录均在 backend.py 指定的只读路径。不要把认证、原始数据、其他实验产物挂给 Agent。若另接兼容的 ChatOpenAI 后端可安装 langchain-openai 并设置 COMPATIBLE_MODEL、MODEL_URL 和认证环境，结果不属于本实验。

单题使用 python deepagents_base/main.py adhoc 0067-000。批次 freeze.sh 在 tmux 的 daformal 中启动 launch.sh。中断后 bash launch.sh 跳过 done.json，未完成但已有模型调用的目录需人工核实，禁止覆盖或因分数再采样。仅复评可执行 python deepagents_base/grade.py formal，已有同哈希分数会复用。通信异常的恢复独立保存，先重现首轮，随后按以下次序运行。首轮与恢复分母均为 40，不能相加。

```bash
python recover.py
python prefix.py
python analysis.py formal
python analysis.py complete
python inspect_cases.py complete 0 20
```

recover.py 从冻结副本只改响应解析与相同首轮回包复用，恢复一轮里较早发出完整工具请求的任务。prefix.py 处理 JSON 对象后有额外尾文的情况，只解码完整的首对象。后续消息不能当作看过工具结果。二者判据不读取测试成绩，按原始通信事件构造 lost.json 和 prefix.json。未受影响任务使用同一份文件的软链接。freeze.sha256、recovery.sha256、prefix.sha256 对应三个阶段。rpcfix、rpcprefix 均可由脚本还原。独立评分按初终稿 SHA 去重。

## 原始日志索引

在实验目录下将 K 替换成 manifest.json 的 task_id。第一轮为 .runs/formal/K，通信恢复依次为 .runs/recovered/K 与 .runs/complete/K。每目录 prompt.txt、workspace.json、isolation.json、messages.json、events.jsonl、calls/N/{request.json,rpc.log,events.jsonl,result.json}、exec/N/{event.json,test.py}、draft.py、final.py、done.json、cleanup.json 分别存任务、容器、环境、公开消息、回调、通信、命令与快照、交付与清理。评分保存在 .scores/阶段/K.json。合成检查在 .runs/fixture_rpc，四题冒烟在 .runs/smoke7 和 .scores/smoke7。早期联调目录与正式数据分离。仅发布脚本和脱敏统计。无原始数据权限可核查 CSV、JSON 和哈希，无法重新生成。
在原始实验机 .runs 和 .scores 完整时，执行 python audit.py 可重建逐题归因表并复核通信次数。case_notes.txt 按 sample.txt 顺序保存人工离线判断，不进入 Agent。
