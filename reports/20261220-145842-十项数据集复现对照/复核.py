from pathlib import Path
import csv,statistics,datetime,zoneinfo
d=Path(__file__).resolve().parent
def file(glob):return next(d.parent.glob(glob))
def table(glob):
 p=file(glob)
 with p.open() as f:return list(csv.DictReader(f,delimiter='\t' if p.suffix=='.tsv' else ','))
def total(a,k):return sum(int(x[k]) for x in a)
def pct(x):return f'{100*x:.2f}%'
rows=table('20261217-165401*/终选*.tsv')
assert len({r['名称'] for r in rows})==len(rows)==10
rest=table('20261217-165401*/REST*.tsv')
assert len(rest)==106 and total(rest,'变异数')==228 and all(x['明确版非空']==x['模糊版非空']=='true' for x in rest)
s=table('20261220-020255*/直出全量*.csv')
assert (len(s),total(s,'sound'),total(s,'miss'),total(s,'fp'))==(291,102,127,57)
q=table('20261214-151915*/需求逐项目.csv')
q=[x for x in q if x['project']!='合计']
assert (len(q),total(q,'n'),total(q,'passed'))==(8,2036,573)
macro=pct(statistics.mean(int(x['passed'])/int(x['n']) for x in q))
assert macro=='32.34%'
t=table('20261214-151915*/套件逐项目.csv')
assert (len(t),total(t,'valid'),total(t,'total'),total(t,'killed'),total(t,'mutants'))==(165,4803,6028,1788,12130)
valid,mut=[pct(statistics.mean(float(x[k]) for x in t)) for k in ('validity','mutation')]
assert (valid,mut)==('74.67%','16.11%')
a=table('20261220-140514*/任务明细*.csv')
b=table('20261220-140514*/逐PR*.csv')
assert (len(a),sum(int(x['cases'])>0 for x in a),total(a,'passed'),total(a,'cases'))==(517,507,4360,6720)
b=[x for x in b if x['scope']=='fixed']
assert (len(b),total(b,'detected'),total(b,'strict'))==(330,109,10)
assert 1878+368+31+174+4599==7050
print('10 项唯一，RESTestBench 106 对、228 变异，LLMforTDD 7050 条描述。')
print('SpecGuardBench 102/291，Req2Test',macro,'TestSuiteBench',valid,mut,'TestExplora Lite 507/517、109/330、严格 10/330。')
if __name__=='__main__' and '--export' in __import__('sys').argv:
 status=['已核查 106 对文本和 228 个变异，未见模型成绩','隐藏实现，含补跑和格式修复，291/291 可评分，检出 164，正确版误报 57，Sound 102（35.05%）','最新合并 2051 条，2036 计分，573 通过，项目等权 Pass@1 32.34%，该轮未跑变异。11 月 20 日独立批次 KillComplete@1 为 13.6%','全量 165 个程序，程序等权有效率 74.67%，变异得分 16.11%','核对说明与数据入口，未见模型成绩','全量已运行，Lite 从全量提取。含重试与环境修复后，507/517 配对，HP 64.88%，公式 F2P 109/330（33.03%），EC 81.03%，CFG 62.57%，Num 13.00','核查四个应用的测试与注入入口，未见模型成绩','核查复现包入口，未见模型成绩','核查复现说明，未见模型成绩','核查论文表 1 和评测脚本，未见模型成绩']
 rows[2]['指标']='Pass@1、KillComplete@1、变异召回、API F1、覆盖率 Jaccard'
 rows[4]['指标']='HP、实例内失败转通过比例的宏平均、EC、CFG'
 rows[5]['指标']='HP、PR 级 F2P、EC、CFG、平均测试用例数'
 rows[5]['规模']+='，Lite 517 条、330 个 PR'
 rows[5]['输入输出']='接口与行为文档生成可执行测试，可选源码'
 rows[0]['来源']='EASE 2026'
 rows[9]['论文']='https://doi.org/10.1016/j.jss.2025.112531'
 for r,v in zip(rows,status):r['本地记录']=v
 keys=['编号','名称','来源','规模','输入输出','指标','本地记录','论文','工件']
 with (d/'十项数据集对照-12-20.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore',lineterminator='\n')
  w.writeheader();w.writerows(rows)
 md="""# 十项数据集与复现进度

沿用[12 月 17 日终选清单](../20261217-165401-需求到可执行测试十项终选/README.md)和原顺序，4 项有实验记录，6 项只找到资料或工件核验。复核原论文、公开仓库与历史结果，未重新跑模型，未新增选题或基线，未另做 InsightPro 检索。[下载对照表](十项数据集对照-12-20.csv)

| 数据或配套工件 | 来源 | 规模 | 输入输出 | 主要指标 | 已核实进度 |
|---|---|---|---|---|---|
"""
 for r in rows:
  md+=f"| [{r['名称']}]({r['工件']}) | [{r['来源']}]({r['论文']}) | {r['规模']} | {r['输入输出']} | {r['指标']} | {r['本地记录']} |\n"
 md+="""
## 读数说明

- [SpecGuardBench 全量](../20261214-194523-全量不可评分样本补跑/全量不可评分原因与补跑-12-14.md)最初 232 条可评分，89 条 Sound。补齐后的 102 条包含重试。该设置隐藏参考实现，区别于作者默认输入。
- [11 月 20 日旧轮报告](../20261120-161942-Req2Test最终结算/官方最终报告-11-20.md)仅用于说明此前已做过变异评测。[双基准历史复核](../20261214-151915-双基准复现失败归因/双基准复现失败归因-12-14.md)中，Req2Test 的 5086 为全库映射数，正式 eval 为 2051，逐任务通过率 573/2036 为 28.14%。TestSuiteBench 展开 6028 项，有效 4803，击杀 1788/12130 个变异。表中两项都使用项目等权。
- [TestExplora 复算](../20261220-140514-TestExplora精简集复算/精简集指标与环境修复-12-20.md)的 109 个 PR 至少有一例失败转通过。若要求整份 PR 的任务完整、Head 可计分用例全过、无执行错误且有翻转，则为 10/330。官方完整聚合器未核实，数值仅作本地复算。SpecEngineeringBench 的 F2P 先计算每个实例中发生翻转的测试占比，再按实例等权。
- WebTestPilot 原生执行浏览器动作，独立脚本需另做适配。后三项为 Java 论文配套数据。LLMforTDD 的 7050 是论文表 1 中的描述数，和三机环境验证所用的 TDD-Bench Verified 属于不同工作。

在完整归档的本目录运行 python3 复核.py，可根据相邻目录的证据核对分母和关键比率。见[核验记录](核验记录-12-20.txt)。
"""
 md+='\n北京时间 2026-12-20 14:58:42 开始，'+datetime.datetime.now(zoneinfo.ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M:%S')+' 完成。\n'
 (d/'十项数据集与复现进度-12-20.md').write_text(md)
