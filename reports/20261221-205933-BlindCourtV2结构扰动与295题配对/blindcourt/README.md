# BlindCourt V2

入口为 agent.run。模型从需求与公开契约生成规约，matrix.py 在布尔抽象上选取区分状态，ledger.py 拆分原生 Python 用例。native.py 只能在隔离容器中运行模型代码。容器测试探针仅表明实际触达和对候选扰动的敏感性。Protected-F2P 是对潜在缺陷的保护标记，实际翻转由后续独立评分决定。旧的人工替身生成路径已移除。
