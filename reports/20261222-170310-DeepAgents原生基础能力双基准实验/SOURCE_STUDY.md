# DeepAgents-Base 源码学习记录

北京时间 2026-12-22 17:03:10 开始，4x3090，三个仓库以独立 third_party 下浅克隆为准。InsightPro 以 software testing agent 检索到 swe-agent-I0039 提及事件与环境隔离。实际接口按下面源码和安装包核对。只有 Deep Agents 和其 LangChain、LangGraph 依赖参与执行，版本见 requirements.txt。

## [Deep Agents 0.7.54](https://github.com/langchain-ai/deepagents/tree/bb3a0ee859926294fe94d97185097e52d23d8d3e/libs/deepagents/deepagents)

graph.py 的 create_deep_agent 解析模型及 profile、后端、提示和子任务。第 749 行未传后端时得到 StateBackend，文件存在状态中，不是仓库。backends/protocol.py 定义 ExecuteResponse、文件传输结果及接口。backends/sandbox.py 的 BaseSandbox 把目录、读取、写入、编辑、glob 和 grep 转成沙盒命令，execute_with_offload 用包装命令将超长输出写入 capture_path。具体服务必须提供 id、execute、upload_files 和 download_files。使用同一 Docker 容器实现这些入口，禁止连接宿主文件系统工具。

graph.py 约 990 行开始组装 FilesystemMiddleware、可用时的 SubAgentMiddleware、父级通知、自动摘要及 PatchToolCallsMiddleware，再叠加 profile 中的额外中间件、可选 skills、提示缓存、可选 memory、人审和内容处理。middleware/filesystem.py 将工具接入请求，按模型、后端能力提供文件和执行操作。规划通过 profile 的 TodoListMiddleware 提供 write_todos。通用子代理由 general_purpose_spec 注册，task 将任务交给独立消息上下文，沿用同一个后端和模型预算。没有添加研究角色。摘要将长历史压缩，不能替代独立原始记录。自定义 ChatModel 必须保留消息序列并实现工具绑定。

graph.py 第 1093 行 create_agent 进入已安装 langchain 1.7.1 的 agents/factory.py。创建 ToolNode，绑定本轮工具，model_node 返回带工具调用的消息后路由到工具，工具结果写回，下轮可继续或正常结束。第 1943 行 compile。用回调记录参数、结果、异常和模型消息。框架允许本地调用，提供模型与容器即可，不依赖 LangSmith 服务。

## [LangGraph 1.3.5](https://github.com/langchain-ai/langgraph/tree/88bcebd3ffcc98d1ddc0ec80ce65283b8f43e99e/libs)

langgraph/langgraph/graph/state.py 的 StateGraph.add_node、compile 把状态通道和条件边编译成图。pregel/main.py 的 invoke 和 stream 经 PregelLoop.tick、runner.tick 推进，pregel/_loop.py 的 _put_checkpoint 负责配置保存器时的状态持久化。prebuilt/langgraph/prebuilt/tool_node.py 的 ToolNode._func 和 _run_one 分派工具及校验返回，异常按配置传播或作为消息。工具可并发，一次模型请求、工具个数和图步数不等同。子图、流事件、带线程 ID 的 checkpoint 和中断恢复由框架提供。这里沿用 Deep Agents 的 9999 递归配置，另计实际请求，任务间按冻结标记恢复，不承诺恢复消失的 Docker 进程。

## [SWE-Agent 1.1.0](https://github.com/SWE-agent/SWE-agent/tree/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent)

run/run_batch.py 的 RunBatch.run_instance、_run_instance 分派实例。agent/agents.py 的 run、step、forward_with_handling、forward、handle_action 和 handle_submission 负责模型请求、动作解析、环境返回和提交。tools/tools.py、tools/parsing.py 及命令包描述可用动作，environment/swe_env.py 的 SWEEnv.communicate 和 execute_command 接入 SWE-ReX 环境。history_processors.py 的 LastNObservations、ClosedWindowHistoryProcessor 等处理旧输出，agent/models.py 检查实例及累计开销。save_trajectory 独立保留轨迹。借用其批量任务单独记账、区分工具失败与任务结束的思路，不复制修补流程、命令包或提示词。
Tue Dec 22 17:05:09 CST 2026
