# DeepAgents-Base 运行边界

北京时间 2026-12-22。只运行 DeepAgents-Base。根据用户最新指示保留框架默认限制，撤销原提案的 80 次、30 分钟上限。没有自行指定图步数、工具次数、历史长度、工具截断、模型思考轮数或容器 CPU、内存额度。批量并发仅负责调度，实际工具若传入超时按工具要求执行。模型配置和基准格式遵守题设。独立评分保留基准原有超时。

1. main.py 用 create_deep_agent(model=model, backend=e) 创建官方图。仅传用户任务和被动日志回调。主循环、子代理选择、历史、停止、摘要及文件操作由 Deep Agents 管理。当前版本 graph.py 396 行说明在无匹配 profile 且不传 system_prompt 时允许没有系统消息。实际工具以每次 request.json 为准。本轮自定义模型收到 ls、read_file、write_file、edit_file、delete、glob、grep、execute 和 task。没有人为加上 write_todos。
2. model.py 是 LangChain BaseChatModel，只负责绑定官方工具、传递完整当前消息、把结构化响应解析为 AIMessage 和工具调用。transport_rpc.py 使用已有登录的隔离模型接口，临时线程 environments 和 dynamicTools 均为空，isolatedDynamicTools 打开。每次一个 turn，线程不执行工具，不接受服务端工具请求，校验返回的模型和推理强度。LangGraph 保存上下文，模型通道不另存任务状态。通信错误至多发起三次传输并逐次计数，不重生成失败任务。服务提供商实际收费和服务端运算无法从回包验证。
3. backend.py 在 Docker 内实现 BaseSandbox 的执行和传输。真实仓库只读，临时测试区、缓存和长输出目录可写，非特权用户、断网，镜像中没有任务 Git 历史。SG 由 images.py 在可信准备阶段恢复对应参考实现，去掉参考测试，模型看不到补丁。TE 使用 Base 源码和只读依赖。工具可并发发起，底层命令和快照取锁串行。命令后捕获 /tmp/test_delivery.py，见 experiment_config.json 的首稿定义。仅记录已落盘状态，单条命令内部瞬时版本不可见。
4. 模型执行进程不能读取评分结果。grade.py 等本组全部终稿写出后在独立容器运行两份文件，按源文件哈希去重，仅在同题同版本复用完全相同的代码。SG 对照 [官方论文](https://arxiv.org/abs/2610.16870) 和本机 README、SC-align/factory_oracle_harness_guide.md。TE 参考 [官方仓库](https://github.com/microsoft/TestExplora)。本轮用原样本的本地评测协议，区分与官方指标的对应关系。
