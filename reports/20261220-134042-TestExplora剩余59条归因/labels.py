"""Manual causal coding. One primary label per original failure and a separate retry observation."""
labels={}
def add(group,ids,why,retry='同类问题仍出现'):
    for k in ids.split():
        assert k not in labels
        labels[k]=(group,why,retry)
m='生成测试'
p='提示词或任务设计'
v='前后版本接口差异'
e='运行环境'
u='环境迹象未复跑'
h='测试与实现共同触发'
add(e,'0038-000','仓库自己导入 Python 2 的 StringIO。修复版改用 six，原测试在同一 Python 3 环境能开始执行。')
add(e,'0900-000','仓库初始化用 Python 2 的 string.maketrans，补丁增加兼容分支。')
add(u,'0442-000','已有记录显示容器因只读文件系统未能启动，无法评价测试逻辑。','安全范围排除，仅核对原有日志')
add(u,'0644-000','仓库自带测试辅助模块在收集时无法加载 conftest，未证明可单靠依赖解决。','安全范围排除，仅核对原有日志')
add(u,'0714-001','仓库导入阶段依赖字段构造函数拒绝参数，符合依赖代际不匹配的表现。','安全范围排除，仅核对原有日志')
add(m,'0060-001','将单文件 dacite 当成包，从不存在的 exceptions 子模块导入。','改用同样不存在的 dacite.config')
add(m,'0228-000','生成的函数标识符中有空格，解析阶段已失败。','再次产生函数声明语法错误')
add(m,'0253-002','将表情直接写进 Python bytes 字面量。')
add(m,'0351-000','用字典代替位置序列构造 frames，键 id 被当作时间解析。','又引用不存在的 watson.exceptions')
add(m,'0502-000 1348-002 1348-003 1363-000','凭空使用 pypika.exceptions，此版本异常类位于 pypika.utils。')
add(m,'0574-000','自定义 Backend 子类漏传 backend_name，提示词例子已展示此关键字。')
add(m,'0650-001','测试直接使用未导入的 OP_3，模块加载即发生 NameError。')
add(m,'0717-000','使用 tinydb.table，当前版本的表类在 tinydb.database。')
add(m,'0742-000','异常名见于文档，但模型猜错模块层级，漏掉 settings。','重试改为括号不匹配的语法错误')
add(m,'0800-000','猜测 Verbosity 在 cleo.io.verbosity，实际定义在 cleo.io.outputs.output。','又猜测了 outputs.verbosity 路径')
add(m,'0879-003','从包顶层导入未导出的 Exit，实际位于 __main__。')
add(m,'1079-000','从不存在的 elastalert.exceptions 导入 EAException，本版使用 elastalert.util。')
add(m,'1090-000','测试对常量所在模块和名称的假设与目标版本不一致。')
add(m,'1097-005','假设 kopf.structs 导出 logging，提示词未指定这条导入。','换成了本版没有的 kopf._core')
add(m,'1196-000','原始回答存在括号不匹配。另含提示模板指定的不可用 GlobalConfig 导入。','修正语法后卡在模板指定的 GlobalConfig')
add(m,'1199-000','最先从错误的模块导入 PatroniCtlException，同时还含模板中的 GlobalConfig。','卡在模板指定的 GlobalConfig')
add(m,'1201-000 1340-000','参数化用例使用 pytest 保留名 request，收集时整文件被拒，诊断副本仅更换参数名即可配对。')
add(m,'1455-000','在断开连接后阻塞发送，另有无等待上限的接收。限时诊断副本完成 27 个用例，保留失败记录。','另一次在上下文终止时阻塞')
add(m,'1520-001 1520-002 1520-003','假设存在 pynubank.exceptions，当前版异常可从 pynubank.nubank 获取。')
add(m,'1525-000','对不存在的 TEMPLATES_DIR 进行 monkeypatch，夹具建立即失败。','改为引用不存在的 colors 属性')
add(p,'0342-000','输出模板要求从 sh 导入 StreamReader，运行时导出名单不包含它。')
add(p,'0390-000 0393-000 1187-000 1193-000 1198-000','输出模板给出 GlobalConfig 导入，仓库把该模块替换为配置实例，导入类失败。')
add(p,'1200-000','模板给出的 GlobalConfig 导入与模块实际导出不符。','重试另有语法错误')
add(p,'0662-000','模板要求导入 fourFn.test，但该函数只在脚本直接运行时定义。')
add(p,'0899-000','模板将 assertLess 当作测试模块的顶层函数，实际为断言方法。')
add(p,'0783-000','文档示例用 namespaceidx，生成测试照用，实际构造参数为 NamespaceIndex。')
add(p,'0456-000 0456-001 0457-000','模板同时列出分别依赖两代 Pydantic 的 ScheduledTask。单进程直接导入两套实现冲突，分开加载的诊断副本可配对。')
add(p,'0319-000','模板要求直接导入仓库 Test 类，pytest 连带收集旧测试。超时栈指向仓库测试，单收模型定义的 11 条均完成。','再次阻塞在仓库自带测试')
add(p,'0891-001','模板同时列出多平台私有模块，Linux 无法直接加载 AIX 原生扩展。条件导入可缓解，但不能在本机验证全部平台。')
add(p,'1425-000','源数据文档为空，首次回答没有可执行测试。','重试代码漏 import pytest')
add(p,'1425-003','源数据文档为空，首次回答没有可执行测试。','重试代码缺少多项导入')
add(p,'1425-004','源数据文档为空，模型明确拒绝猜测行为。','三次重试都没有可执行测试')
add(h,'0594-000 0594-001','模型为分块步长不大于零的输入指定了文档未承诺的异常。实现循环不前进，两个版本都超时。')
add(h,'0939-000 0943-000','提示称无有效配置时返回空字典。解析器在两种解析都不匹配时把同一行放回，循环未推进。输入能触发实现挂起，不宜算成错误断言。')
add(v,'0782-000','文档提到的时间上限常量由补丁增加，旧版没有。','换了同组新增常量，旧版仍无此属性')
add(m,'0840-000','旧版缺少补丁新增的异常模块，新版模块已存在，测试仍把 FrameUnexpected 从错误位置导入。','从连接模块导入同一新增异常')
add(v,'0841-000','测试导入 HeadersReceived，事件类由补丁增加。','从另一入口引用同一新增事件')
add(m,'1117-001','旧版缺少补丁新增的 choose_encoder，新版仍因错误导入 prometheus 而无法收集。','又从 exposition 导入 prometheus')
add(v,'1173-000','文档指定的 WalBlobLengthError 是补丁新增异常，旧版无法在文件顶层导入。')
add(v,'1173-001','文档指定的 LsnMismatchError 是补丁新增异常，旧版无法在文件顶层导入。')
