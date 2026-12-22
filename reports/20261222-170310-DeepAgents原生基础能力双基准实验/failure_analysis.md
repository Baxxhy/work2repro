# 逐题失败复核
北京时间 2026-12-22。40 题、33 个项目，未严格达标 33/40（82.5%）。按首先能确定的主要障碍归一类。次因和不确定性见各行。断言冲突不一定证明需求解释有错。

|主因|SG /20|TE /20|合计 /33|
|---|---:|---:|---:|
|A 环境、协议或跳过|1|2|3 (9.1%)|
|B 对象、调用与状态|9|1|10 (30.3%)|
|C 规则理解|2|0|2 (6.1%)|
|D 场景或路径遗漏|3|5|8 (24.2%)|
|E 断言与参考结果冲突|1|7|8 (24.2%)|
|F 自主执行中断|0|1|1 (3.0%)|
|U 触发原因未定|0|1|1 (3.0%)|

序号从 sample.txt 第 1 行开始。以实际落盘的测试命令计数。对照服务器 .runs/complete/任务号 下的 final.py、events.jsonl、exec 与 .scores/complete/任务号.json 的 results.final。已完成生成和冻结后才用于离线解释。

|序号及项目|主因|实跑命令数|有检出|依据及次因|
|---|---|---:|---|---|
|2 astropy__astropy S44|B|1|0|列表输入本身合法，检查器在 add_column 后却读 list.info。自动列名场景在比列名前就中断。|
|3 pydantic__pydantic S36|C|0|0|空后缀时仍拼出所谓不匹配样本并要求拒绝。所有字符串都以空串结尾，L30 反向断言错误。|
|5 pandas-dev__pandas S8|B|0|0|把 Series 当 StructAccessor.field 的接收者，L22 在访问 _data 时失败，尚未检查表达式列名。|
|6 Netflix__metaflow S24|B|0|0|模拟 StubGenerator 缺 _current_name，装饰器文本断言前就抛 AttributeError。|
|7 pypa__hatch S65|B|0|0|把 object() 传作构造器接收者，无法写入 env，尚未验证初始化。|
|8 sympy__sympy S22|D|0|0|多项式格式覆盖了二次、负数及分数幂，最大正整数指数为 2。错误分支在指数达到 3 时才与原行为不同。|
|10 matplotlib__matplotlib S41|D|0|0|测了五个已知名称和一个长非法名，漏掉空字符串。后者在目标变体被当成有效后端。|
|11 mwaskom__seaborn S21|A|0|0|L13 返回元组对，L23 使用双参数检查函数。评分器要求字典和单参数，检查键时遇到不可哈希数组。|
|12 scikit-learn__scikit-learn S20|B|0|1|一例返回身份检查已能检出错误，另一例把两个列表传给残差计算，列表无法相减。|
|13 pytest-dev__pytest S3|C|0|1|L27 把反斜杠和字母 t、n 当成实际制表符与换行。另有用例检出错误，但参考版整套失败。|
|14 astropy__astropy S12|B|2|0|给比较函数传普通 object 且未指定可解析格式，参考版拒绝。另有多处 is False 等断言不符，改后复跑仍失败。|
|15 pydantic__pydantic S16|B|2|0|computed_field 测试读取 property.func。前后两轮属性假设都不对，未验证描述是否来自文档字符串。|
|16 pandas-dev__pandas S25|B|1|0|L16 调用了不存在的 BlockManager.from_arrays。还给 case 多加 expected_n。生成期 pytest 另因只读路径 test-data.xml 中断。|
|18 pypa__hatch S16|B|1|0|环境配置替身的内部矩阵缺 hatch-build，三个用例均在弹出内部配置时抛 KeyError。|
|19 mlflow__mlflow S12|E|1|1|核对异常之外还核对转发细节。目标被检出，同时拒绝非目标 S9。能确认非目标失败，尚不能断定该额外检查在业务上错误。|
|20 mwaskom__seaborn S25|D|0|0|改变 legend 和 color，但没有让非空 label 与 legend=False 同时出现。L32 对内部开关的断言无法触发此条件下的错误。|
|21 BeehiveInnovations/zen-mcp-server 1529-000|A|2|0|两个异步用例均跳过，另一个缓存测试通过。曾先跑到文件不存在，重新写后执行也没有覆盖两个异步行为。具体跳过原因待核。|
|22 konradhalas/dacite 0067-000|U|1|0|12 例检查值转换、嵌套类型等，两版全通过。变更涉及泛型集合构造，未证实测试触发该差异，不能认定断言过弱。|
|23 msiemens/tinydb 0717-000|D|1|0|检查表实例缓存和容量字段，没有通过实际查询及淘汰顺序观察 LRU 行为。|
|24 itamarst/eliot 0867-000|E|2|0|L18 固定使用 @ 作为分隔符，Base 通过而 Head 使用箭头，发生 P→F。与旧实现一致，无法证明是看源码导致。|
|25 nolar/kopf 1096-001|A|1|0|两版均在导入时被 Python 数据类可变默认值检查阻止，未执行测试主体。|
|27 Forethought-Technologies/AutoChain 1371-000|E|1|1|已有 3 条 F→P。L64 还要求属性字典不含 return，Head 比预期多一个键，整题失败。额外键是否应禁止尚待核对。|
|29 ZFTurbo/Weighted-Boxes-Fusion 0241-000|E|1|0|L47 的溢出置信度要求为 2，两个版本实际均为 1。预期与两个版本冲突，需求是否能推出 2 未确定。|
|30 Yelp/mrjob 1534-000|D|0|0|五个日志解析测试两版全过，未针对变更中的无效 JAR 文本构造输入。该细节是否能从给定需求推出待确认。|
|31 MichaelGrupp/evo 0683-000|F|0|0|主 Agent 记录子任务称缺少上下文，随后结束且未落盘。无可评测试，不能归为漏检。|
|32 explosion/thinc 0992-000|D|1|1|已有 2 条 F→P。还构造零列 one-hot 矩阵，Head 计算类别比例触发除零，未抛预期 ValueError。零列是否属有效输入未定。|
|33 hauntsaninja/pyp 0274-004|D|2|0|测试中自定义 run_pyp 和 compare_scripts。5 例通过，但未记录到指定文件的入口，实际调用本地辅助函数，无法据此证明原入口行为。|
|34 httpie/http-prompt 0474-000|E|1|0|第二例要求命令中只有一个 --form，两个版本都输出两行。输入及格式预期需一起复核。|
|35 jaraco/keyring 0343-000|E|1|1|已有 3 条 F→P。L75 替身主动抛 ImportError，测试要求仅记录警告并返回 None，Head 传播了异常。|
|36 wee-slack/wee-slack 0199-000|B|1|0|L46 对不存在的模块属性 w 做 monkeypatch，4 条在建立替身时失败，没有进入目标。|
|37 litestar-org/polyfactory 1251-001|D|1|0|五个用例测常规构造和校验模式，未设置祖先类型对应的工厂覆盖。两版都通过。|
|39 mitmproxy/pdoc 0711-002|E|1|0|L26 固定错误消息正则，Head 报错文案不同。过滤所有模块时还要求空字典，Head 抛 ValueError。|
|40 strawberry-graphql/strawberry 0155-000|E|2|0|L21 和 L32 将成员固定为列表，实际是元组。改后重跑仍失败，也未覆盖重复成员合并。|
