# InsightPro Research Deliverables — 如何从仓库级自然语言需求生成可执行测试，并在无参考实现条件下提高独立缺陷检出、控制合法行为误拒？

- **Task ID**: `reqtest`
- **Requested mode**: `native_multi` (host enforcement: `unverified_by_core`; knowledge: `api`)
- **Observed actors**: `atlas`, `judge`, `main` (delegation observed: `True`)
- **Logging enabled**: `True` (evidence generation: 1)
- **Active ideas exported**: 2 (withdrawn: 0)

## 1. 缺哪条需求才会判错？让测试生成器区分必须澄清的规则和应保留的实现自由 (`atlas`)

- **Version**: v2 | **Verification status**: `partial`
- **Selection rank #1 rationale**: 原创性 4。CONTRA 比较程序在同一输入上的行为差异，TiCoder 向用户核对样例。本卡固定观察，考察补哪条规则会改变允许与禁止的边界，能单独识别两种实现行为不同却都合法的场景。重要性 4。若这种差异能指导有限的查证预算，维护者能保留必要断言并降低误拒。论证 4。限定原子规格范围，冻结候选与测试后用独立实现评分，并用场景提示和等量删除排查替代解释。最先验证完整原始需求中有多少任务存在真实未决项、能找到非镜像且同范围的证据、补后确实纠正隐藏判决，逐层报告任务与项目分母。同时固定问题池记录两种排序首选不同的比例。若两种排序近乎相同、仅遮蔽时获益或自然任务没有可用证据，放弃普遍排序优势。

### Problem
llm-code-generation-P0075 指出要求、允许的实现与评价判据可能错位。对维护者，生成的测试一旦进入持续集成，漏掉必需行为和擅自增加义务都会造成损失。SpecGuardBench 在提供参考实现时已观察到误拒。移除参考后，究竟缺少决定性需求、模型误读明确条款，还是测试根本没到达场景，仍需分开验证。研究问题是能否在看不到正确实现的情况下，提前指出补哪条证据最可能纠正测试判决，并保留规格允许的差异。

### Mechanism
借用 swe-agent-I0092 将发现缺口和利用答案拆开。为同一场景自动生成一组候选可观察记录 z（输入、输出、状态或事件）与可能解释 h，用带原文依据的谓词 C_h(z) 表达允许、禁止或未知。先固定 z，选取能让同一 z 在两种解释下分别被允许和禁止的问题，按涉及的不同场景族占比排序，每族等权。仅以它定位待查文档，模型分歧不能证明有歧义。每次只检索一段版本匹配的公开规范，登记来源与适用范围。若原文已明确则直接使用，明确允许多种结果则保留并集。若仍缺证据，只有所有保留解释均判禁止且有明示依据才产生阻断断言，其他不确定项单列并计入漏检。缺失解释会使此规则失效，有限候选集不构成完备证明。以 SpecGuardBench 图 1 为例，ax 为空时需创建新的图与坐标轴。若屏蔽“新建”条件，复用已有坐标轴能否通过就值得查证。仅凭该条无法要求固定颜色。此遮蔽是拟议干预，尚未运行。 同一场景族指触发同一原文条件、施加同一动作的候选，按原文条件出处与公开入口归组。候选记录可由输入类型、接口说明和假想返回状态构造，只参与筛查。执行判定在真实调用上重读状态，不能读取所需状态则记未判定。最终生成的测试保留所有已有证据支持、可独立检查的义务，缺证据只影响具体争议项。 外部资料与原规格冲突、版本不明或越界时，保留原规格已确定的检查，不从外部新增限制。模型候选只用来排查询顺序，不能作为评分真值。

### Previous Work
- **CONTRA: Discovering and Qualifying Behavior-Changing Questions for Selective Clarification in LLM Code Generation** — https://arxiv.org/pdf/2610.01769 [excerpt; §3.3–3.4，问题发现与筛选]
  - Overlap: 对同一问题提出不同补充条件，并在共享输入上观察行为差异。
  - Difference: 其目标是找出会改变生成程序行为的问题。这里固定观察，判断补充条件是否改变测试应当拒绝的范围。程序行为可以不同而都合法，也可能所有程序都犯同一种错误。
- **Ambig-SWE: Interactive Agents to Overcome Underspecificity in Software Engineering** (paper_id 258443) — https://arxiv.org/pdf/2502.13069 [excerpt; 摘要与引言对 §4–5 的概述]
  - Overlap: 把信息缺失识别、追问、使用答复分开。
  - Difference: 从生成程序转向测试能否在多种实现上给出有依据的判决，单独统计无法判断的范围。
- **SpecGuardBench: Can Coding Agents Construct Reliable Validation Harnesses from Natural Language Specifications?** — https://arxiv.org/pdf/2610.16870 [excerpt; 图 1、§2–3 开头]
  - Overlap: 已有可执行检查、场景和多种合规或违规实现。
  - Difference: 保留多实现判据。移除生成端参考实现并检验哪些需求证据会改变误判，原论文分数不可直接比较。
- **TestExplora: Benchmarking LLMs for Proactive Bug Discovery via Repository-Level Test Generation** — https://arxiv.org/pdf/2602.10471 [excerpt; §1、表 1 与数据流程图]
  - Overlap: 用文档推断意图，在真实缺陷修复前后验证。
  - Difference: 用作真实缺陷迁移验证。单个修复版本不足以判断其他合法实现。
- **Benchmarking LLM Agents for Behaviorally Adequate Test Generation from Software Requirements** — https://arxiv.org/pdf/2610.36584 [excerpt; 摘要与定义 1–2]
  - Overlap: 已隐藏目标实现，比较生成测试与开发者测试杀死的变异体。
  - Difference: 另测公开需求证据对合法实现拒绝和独立缺陷漏检的影响，隐藏实现本身不构成创新。
- **Learning to Ask Good Questions: Ranking Clarification Questions using Neural Expected Value of Perfect Information** — https://aclanthology.org/P18-1255.pdf [excerpt; 式 1 及其解释]
  - Overlap: 根据可能回答的价值排列问题。
  - Difference: 借用信息价值视角。用可执行判决变化作为代理量，并单独检验它能否预测真实收益，不主张首创按价值提问。
- **Auditing and Decomposing Feedback-Driven Evolution in LLM Test Generation under the Oracle Problem** — https://arxiv.org/pdf/2608.19626 [excerpt; 摘要与引言实验概述]
  - Overlap: 多实现分歧可以暴露评价错误，等预算重采样和安慰剂可检验假增益。
  - Difference: 在测试生成前追踪需求证据干预，独立实现只在冻结后评分。
- **Automated Repair of Ambiguous Problem Descriptions for LLM-Based Code Generation** — https://arxiv.org/pdf/2505.07270 [excerpt; 原文图 1 和摘要]
  - Overlap: 用程序分歧、题目示例分析重复连接的两种解释。
  - Difference: 保留待决解释，用文档原句约束测试可拒绝的范围，不以修复后生成代码的正确率为目标。
- **LLM-Based Test-Driven Interactive Code Generation: User Study and Empirical Evaluation** — https://arxiv.org/pdf/2404.10100 [excerpt; 引言中下划线示例]
  - Overlap: TiCoder 询问具体输入和期望结果是否符合意图，并返回认可的测试和匹配程序。
  - Difference: 本研究从原有仓库资料查证，允许多个结果合法或暂时无法判定，主评测为独立缺陷检出与合法误拒。

### Novelty Check
- **Already-done test**: 若现有方法已在相同观察记录上以合规判决变化排序问题，并在隐藏参考实现、固定检索预算时以额外合法实现及独立缺陷检验，方法主张重复。程序输出不同不能直接推出一方违规。
- **Remaining contribution**: 可证伪预测是同额文档预算下，优先查证会改变判决的规则比优先查证会改变输出的问题检出更多独立违规，合法误拒不增加。若只是减少断言，等数量随机删除也应取得同样效果。
- **Unresolved risks**: "OpenAlex 和部分 Semantic Scholar 引文请求返回 429。已用 Crossref、arXiv 及 CodeClarQA 的 Semantic Scholar 引文补查。对主动规格学习、交互验收及并行新工作仍有漏查风险。"

### Experiment / Validation Plan
先按仓库分层，记录候选数、可回放数、存在额外合法实现和独立违规证据的任务数。SpecGuardBench 隐藏目标实现和相关测试、镜像文档及历史泄露。先在原始完整需求下测真实缺口，再对有多条信息的任务自动遮蔽条件或结果短语，固定场景，比较不补、补原文、补等长无关真句与补场景构造提示。只有补原文独有收益才继续。另在自然任务以同一检索池和预算比较直接生成、相关性检索、CONTRA 式分歧筛选、判决变化筛选和等量随机删断言。固定模型、令牌、执行和检索次数，生成后冻结再测。记录每任务违规检出率、合法误拒率、未判定率、编译与到达率及项目分布，未判定和不可运行不计检出。按项目配对报告差异。TestExplora 另报缺陷版失败且修复版通过及独立复核的缺陷归因，单一修复版不作多合法性证据。禁止生成端使用修复历史、评分实现或逐题人工模板。 SpecGuardBench §3.1 以单条原子规格为判据。补充文本只能释义原有词义或还原被遮蔽的同一条款，不得引入其他义务。若文档额外规定颜色，即使有效也不能按原任务标签计分。自然任务、受控遮蔽任务分表，受控实验固定完整原文对应的秘密判据。把缺少可补信息的真实任务保留在总体分母，避免只在可恢复任务上选样。 首先在完整原始需求中按任务和项目统计有无未定判断、是否存在独立同范围材料、补充后是否纠正隐测判决这三层分母。将未定项按原文出处归档，匿名复核一份随机样本以区分模型误读与原文确实缺信息，复核标签不回流生成。排查镜像原句、仓库测试和历史修复泄露，另开故意放回镜像的污染对照，不纳入自然增益。所有候选解释、排序、测试冻结后，仅以独立构造的隐藏合规与违规实现判定检出和误拒。固定同一候选问题池和单段检索预算，在看结果前标记两种排序首选不同的任务，报告其占比、项目分布和同任务差值，保留所有任务总体结果。

### Failure Conditions
若原始自然任务几乎无可补证据、收益只在人工遮蔽后出现，放弃自然缺口普遍存在的主张。若场景提示即可恢复效果，转向可达性。若简单检索、CONTRA 或同量删断言已相当，放弃排序优势。若误拒上升或靠大量无法判断换取低误拒，策略不成立。 若两种排序首选几乎完全一致，则无法支撑普遍的排序优势，只保留分歧子集诊断。若增益仅来自镜像条款泄露或超范围约束，则否定信息补充机制。

### Scientific Potential
有条件。最值得验证的是维护者可否预先识别会影响判决的信息。最薄弱的前提是现有仓库中确有独立、适用、可检索的条款，而且自动生成的竞争解释可信。尚无实验结果，先做原文恢复对照。

## 2. 当增加测试反而降低验收质量，从自然语言需求合成受共享假设约束的可执行测试集 (`suite`)

- **Version**: v2 | **Verification status**: `partial`
- **Selection rank #2 rationale**: 原创性 3。执行矩阵分析和潜在、有效检出分离已有研究。增量集中在共享假设能否指导构造更有效的代理或改写唯一检出见证。重要性 4。若能让整套测试在合法实现通过并保住独立缺陷检出，可直接用于验收。论证 3。固定矩阵已确定并集，同一模型从同一需求构造代理与断言可能共享误读，尚须说明如何识别一个代理确实只违反一条规则。历史 507 题中有 132 题有翻转且修复版未全过，其中 123 题（93.2%，69 个项目）事后可选出无修复版失败且保留翻转的完整函数，另 9 题分布在 7 个项目。此为事后记录，无法保证盲选或真实重放同样有效。最先验证代理标签是否经独立复核成立，再与等预算矩阵筛选加普通改写比较，单列被救回的唯一检出。若打乱连边无损、代理错标主导或仅删减即达同效，放弃共享假设带来增量的主张。

### Problem
llm-code-generation-P0074 指出测试和程序都可能出错，swe-agent-P0047 要求在无缺陷提示下发现错误。更具体的难题是正确性与检出在组合时不对称。一条有效见证即可揭示差异，一处错误假设也可能使整套测试无法在合规版本通过。多个测试复用同一假设时，按单条估分或按数量分配风险会误判增量。TestExplora 本地 507 题的固定记录上，截取前五例将整套干净且有翻转从 34 变为 55，却将有翻转从 166 降至 95。这是探索性取子集复算，不能推断误报成因、官方 PR 指标或新方法效果。

### Mechanism
借用 llm-code-generation-I0299 的独立语义变异检验思想，改为生成前的双侧压力测试。Agent 先从公开需求、签名和文档抽取条款与可追溯的未决选择，构造一小组满足硬条款且可运行的替代行为和一次只违反一条硬要求的反行为。相同来源、对象和作用域的选择在各调用间共享，例如同一接口的返回表示。选择由实现决定还是每次调用都能变化必须有文本依据，否则分别建模。将不确定前提和用例依赖编译成有限布尔约束。每条候选测试 t 在合法世界上的拒绝集为 F(t)，在有明确违规证据的世界上的检出集合为 K(t)，均通过隔离执行生成。对套件 S 用两种集合的并集计算风险与收益。关键干预是若某个 t 是某项违规的唯一见证且引入新风险，求出最小冲突假设，让 Agent 对原调用作局部重写，例如把未规定的固定排序换为需求要求的成员与重数检查，然后重新执行。只在 F 严格缩小且原有 K 不丢失，或 F 不扩张且 K 严格扩张时接受。总体在给定测试数量、推理与执行预算以及合法世界误拒上限下最大化分条款覆盖。若缺少可执行证据则报告未知且不计已覆盖，空集、恒真测试和弃权不算达标。输出可运行 pytest。只保证相对于有限模型的集合关系，和现实符合度另行评测。 仅在测试隔离且顺序稳定时采用集合并集。最终必须对整个文件正序、逆序和隔离运行，冲突时报告不稳定并退回独立环境复验。固定执行矩阵已经足以计算所有并集。假设关联只有在改变代理场景或生成新的修订候选时才能带来信息增量。

### Previous Work
- **TestExplora: Benchmarking LLMs for Proactive Bug Discovery via Repository-Level Test Generation** — https://arxiv.org/pdf/2602.10471 [excerpt; 表 1 与 §3.4]
  - Overlap: 以文档驱动缺陷发现，记录修复前后翻转。
  - Difference: 把修复版全过与存在翻转分别建模，显式检验取子集带来的损失。
- **Correct Tests Are Not Enough: Measuring and Training Oracle Conversion in Specification-Based Test Generation** — https://arxiv.org/pdf/2609.05879 [excerpt; 引言，部署接口与两类失败]
  - Overlap: 分开潜在与有效检出，揭示更简单的输入可能提高正确率。
  - Difference: 控制相同输入池，研究跨用例共同假设下的增量误拒，仓库生成时不使用参考程序。
- **B4: Towards Optimal Assessment of Plausible Code Solutions with Plausible Tests** — https://arxiv.org/pdf/2409.08692 [excerpt; 引言与例图]
  - Overlap: 从不可靠程序与测试的执行矩阵做贝叶斯选择。
  - Difference: 目标是交付跨允许实现稳定的测试套件，保留唯一见证，非选出一个程序。
- **Two-Stage Reinforcement Learning for Sound and Adversarial Test Generation in Code LLMs** — https://arxiv.org/pdf/2609.03955 [excerpt; 引言，两阶段训练说明]
  - Overlap: 同时要求测试正确并有对抗检出力。
  - Difference: 不靠参考解训练，以共享假设的整套风险和见证为修订依据。
- **The Program Testing Ability of Large Language Models for Code** — https://arxiv.org/pdf/2310.05727 [excerpt; 正确性与多样性评测定义]
  - Overlap: 研究模型生成测试的质量与选择。
  - Difference: 把位置截断作为必须控制的简单竞争解释。
- **SpecGuardBench: Can Coding Agents Construct Reliable Validation Harnesses from Natural Language Specifications?** — https://arxiv.org/pdf/2610.16870 [excerpt; 图 1 与任务定义]
  - Overlap: 分别评价遗漏和误拒，包含场景与检查。
  - Difference: 在隐藏目标实现的自定义设置中，测试修订是否能在压低误拒时保住独有的差异。

### Novelty Check
- **Already-done test**: 覆盖和风险驱动的测试选择、变异过滤、比较测试与程序执行矩阵、先筛正确再追求检出都已有先例。单纯以集合覆盖、缩短套件、加一个检查器为贡献不成立。
- **Remaining contribution**: 可证伪的差异在于从需求追踪跨用例共同决定的假设，并将新增误拒与原有检出同时作为局部改写约束。直接和完整执行矩阵上的普通集合覆盖加等预算重写比较，不能靠少报测试取胜。
- **Unresolved risks**: "不受文档约束的生成代理会一致出错。代理数量、作用域识别和生成顺序混杂。方法可能退化为传统测试集缩减。引文接口限流，不能排除近似工作。"

### Experiment / Validation Plan
先按项目留出，将同一批候选套件提交给整套、自审、前 k、随机 k、按函数分组、无共享假设的逐例风险、同一代理执行矩阵的覆盖优化和完整方案。保持 k、模型、样本、调用、执行与重写步数相同。打乱假设连边作负对照。在 TestExplora 按官方 PR 翻转及修复版通过分别评估，另报本地整套成功。在 SpecGuardBench 按隐藏变异与合规替代双侧评估。记录独有检出、原有检出损失及错误归因。按仓库配对，不将多个用例视为独立样本。 拆成两次消融。固定合法、违规矩阵和原文，仅改变修订时看到的依赖关系，比较真实、打乱和无连边的重写。另固定修订器，仅改变代理构造。重点核查是否救回简单删除会抛弃的隐藏独有检出，或仅清除了其他测试造成的失败。两类情况分开报告。验收采用整套重放。

### Failure Conditions
若只减少测试数量就解释了增益、等成本覆盖与修订已足够、打乱依赖无损，或隐藏评测的检出显著退步，放弃相应机制主张。

### Scientific Potential
若能定量分开缩减带来的假进步和真正检出改善，值得做。最弱环节是替代世界的合法性，首轮应先测这一条件。 132 条翻转但修复版不干净的任务中，依据历史结果事后挑选完整函数有 123 条存在保留翻转且不出错的单函数。故首要竞争解释是选好测试就足够，不能假定复杂重写普遍必要。
