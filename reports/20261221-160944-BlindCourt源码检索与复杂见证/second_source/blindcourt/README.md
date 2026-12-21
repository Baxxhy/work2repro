# BlindCourt 使用说明

输入一条自然语言需求和公开入口。初始测试文件可选。生成、核验、两侧质询和调度使用同一后端的不同会话，默认模型为 gpt-6-luna。调度器可以改规约、改测试或检查证据。程序负责检查动作是否合法、旧证据是否已失效、修订是否破坏已有检出，以及能否提交。

## 准备

使用 Python 3.11 或更高版本，从包含 blindcourt 目录的路径运行。机上要有已登录的 Codex CLI、Docker CLI 和可用的离线项目镜像。宿主侧安装 requirements.txt 中的依赖，镜像内需要项目依赖和 pytest。研究环境的 Docker 端点固定为 unix:///run/mutate-docker.sock，数据根目录为 /root/lby-docker。不会自动构建或拉取镜像。多个任务用独立进程运行，避免多个线程共享 Z3 默认上下文。

    python -m pip install -r blindcourt/requirements.txt
    python -B -m unittest discover -s blindcourt/tests -v

输入 JSON 的示例如下。

    {
      "task_id": "score_api_demo",
      "requirement": "The function score() must return an integer from 0 through 100 inclusive. Any integer within this range is acceptable.",
      "entry_points": ["score_api.py:score"],
      "public_docs": "from score_api import score"
    }

在黑盒模式下使用空目录或只放公开接口的目录。下面的 SCORE_IMAGE 代表本地已存在的 Python 测试镜像。

    mkdir -p public_only
    python -B -m blindcourt.cli --spec-json spec.json --mode blackbox \
        --repo-cwd public_only --runtime-image "$SCORE_IMAGE" --out-dir trial-01

在 TestExplora 的另一档使用 --mode base_aware 和 Base 仓库。SG 使用 --sg --mode repo_explore 和已经遮蔽的仓库。仅向运行器提供该任务允许读取的公开目录。禁止把包含评分、修复补丁或正确实现的实验总目录当作仓库。独立 CLI 依赖调用方准备好访问边界。仓库工具通过本机 Codex 只读模式运行，生成的测试仅由隔离容器执行。旧版 legacy_harness 和单测里的子进程模拟器只供历史对照。

## 审计与实验

- 退出码 0 表示已交付主套件。退出码 2 可能是参数错误或提交被拒。检查 audit_report.json 的 metrics 和 audit_trace。默认 Agent 用 metrics.delivery 区分 verified、fallback 和 missing。fallback 交付当前保留的套件，查看 verification.unverified 和 submit_blockers 后再使用。没有任何有效初稿时仍可能 missing。test_exploratory.py 单列待核验的未定义行为。
- 默认 --orchestration agent，固定顺序基线用 workflow。--ablation 支持 no_fid、no_positive、no_blind、no_rollback。默认 Codex Agent 使用 8 个阶段位置，最多 8 次模型调用。前两步最多修一次规约，随后冻结，依次生成或复用初稿、两侧出题、探针、按冲突编辑和终验。自定义策略与 workflow 仍使用各自的步数限制。
- 提交只表示当前可编码条款和已执行的见证通过了本地检查。Z3 能比较可编码的规则，无法证明语言模型完整理解了原文。未实现对任意 Python 对象、复杂对象构造、任意框架副作用、动态接收者或异步协议的通用证明。字典规则只检查键的存在性，不能证明字段值正确。
- 真实注入由 native.py 在容器内运行，经由 pytest 或 build_cases/check_case 识别用例。未命中、重复命中、依赖缺失或装配失败记为未知。黑盒缺失的直接入口导入仅可在绑定的反事实调用中使用，其他依赖必须真实存在。Base 观察只记录可还原的简单值，不能用来确认真实 F2P，后者需要独立的两版评分。
