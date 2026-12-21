# BlindCourt V2

使用 Python 3.13 与 requirements.txt 中的依赖。入口为 agent.run，依赖模型预算对象和容器执行函数。使用者不得在宿主机运行生成的代码。native.py 仅用于隔离容器，离线测试只执行手写合成夹具。projection.py 对指定入口所在文件生成公开契约视图。matrix.py 对布尔公式求解，ledger.py 以独立测试函数或工厂分支为单位保留修订。

V1 的 CLI 和数据结构已退出当前包，原版保存在历史快照和本地 .v1。实验启动脚本、静态审计和复验入口见本轮诊断目录。
