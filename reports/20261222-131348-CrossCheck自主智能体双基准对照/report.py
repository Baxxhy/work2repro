import csv,collections,datetime
from plan import Path
def rows(label):
    with open(label+'-12-22.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
summary=rows('汇总')
detail=rows('逐题结果')
shadow=rows('补充回放')
pairs=rows('配对检验')
def count(rows,field):return sum(int(r[field]=='True') if r[field] in ('True','False') else int(r[field]) for r in rows)
def rate(a,n=20):return f'{a}/{n}（{int(a)/n:.1%}）'
def ratio(group,f):return rate(sum(int(x[f])>0 for x in group),len(group))
def render():
    print('# 需求对照选例和答案错配检验能提高真实检出吗？')
    print('\n北京时间 2026-12-22 13:13:48 开始。两个 Lite 数据集共 40 题、33 个仓库，四组均按原分母计算。\n')
    for ds in ['SG','TE']:
        c=collections.Counter(r['repo'] for r in detail if r['arm']=='A00' and r['bench']==ds)
        print(ds,rate(sum(c.values()),40),len(c),'个项目。','、'.join(f'{k} {rate(v)}' for k,v in sorted(c.items()))+'。\n')
    print('## 同预算主结果\n')
    print('A00 普通，A10 只开对照选例，A01 只开独立审查和答案回放，A11 两项都开。SG 严格列为 Sound，TE 为 Clean Flip。命中列分别指至少一例拒绝目标变体、至少一例 Base 失败且 Head 通过。正确版全过与命中可能发生在不同题上。\n')
    print('|数据集|组|严格|命中|正确版全过|版本可配对|正确版用例合计|平均调用|平均 tokens|模型累计秒/题|\n|---|---|---|---|---|---|---|---|---|---|')
    for s in summary:
        print('|','|'.join([s['bench'],s['arm']]+[rate(s[f]) for f in ('strict','hit','clean','eligible')]+[s['n'],str(int(s['calls'])/20),str(round(int(s['tokens'])/20)),str(round(float(s['seconds'])/20,1))]),'|')
    print('\n下表按严格达标逐题比较，双侧精确 McNemar 检验，未修正多重比较。零独赢和零独输不证明等效。\n')
    print('|数据集|比较|独赢|平|独输|p|\n|---|---|---|---|---|---|')
    for r in pairs:
        if 'seed' not in r['old']:print('|','|'.join([r['bench'],r['new']+' 对 '+r['old'],r['w'],r['tie'],r['loss'],r['p']]),'|')
    print('''
## 结论

完整组与普通组 SG 同为 1/20，TE 分别为 1/20 和 0/20。两数据集各自双侧精确检验均为 p=1。两套初稿均在相同的 SG 和 TE 各一题严格达标，完整组没有新增达标题，也没有丢失。不能据此声称方案提高了真实检出。四组共只有三道不同题出现过严格成功。

* 设计一配普通自审得到 SG 2/20、TE 1/20，是本轮分数最高的组合。对照计划在 15/40 题中出现了不同场景之间有方向的答案排除关系。严格达标的新增 SG 一题没有这种关系。相较普通组，A10 在正确版运行到的用例总数也从 SG 72 降为 40、TE 156 降为 107，正确版全过的增加可能受套件缩短影响。观察到的是这个策略组合的结果，不能单独归功于形式化。
* 设计二在对照选例基础上使 SG 少一题，TE 持平。完整组只在 intake 一题真正交换过答案。对同一组盲审候选取消逐字引文要求后，完整组可回放错配从 1/40 增至 4/40，14 次都已被初稿拒绝。现有样本不能估计充分适用时的收益。
* TE 唯一组间差异来自 uncertainty-toolbox 0340-000。两份初稿已达标，A00 第五次调用仍有三个导入，第六次输出只剩测试函数，使用未定义的名字，Head 出现 NameError。另三组保住该题。没有证据表明错配机制救回了它。
* 建议暂不扩大端到端实验。先固定同一份有真实输入的测试，让普通自审和独立回放分别找出哪条具体断言错了。人工核查候选的适用前提与确切期望，再判断能否补出自审遗漏的真实缺陷。工程上保留可执行版本即可，不能用 Base 通过率替代真实检出。
''')
    print('\n## 两项设计实际参与了多少题\n')
    print('|数据集|组|计划含错配|初稿记录到观察|任意回放|跨场景回放|错配通过次数/尝试|改过初稿|\n|---|---|---|---|---|---|---|---|')
    for s in summary:
        if 'seed' in s['arm']:continue
        print('|','|'.join([s['bench'],s['arm']]+[rate(s[f]) for f in ('pairs_tasks','obs_tasks','check_tasks','cross_tasks')]+[s['escaped']+'/'+s['cross'] if int(s['cross']) else '无',rate(s['edited'])]),'|')
    print('\nA11 的 40 题中，6 题回放过任一候选答案，只有 1 题实跑了跨场景错配。22 次判据尝试中有 18 次是同场景答案、2 次备选答案、2 次错配。两个错配都被初稿拒绝。其余 4 次正向候选遭拒不能直接等同于发现 4 次误报。A01 与 A11 同时改变了审查视角和回放，无法把结果差异单独归因于交换算法。')
    print('\n补充诊断仅跳过引文的字面匹配，未把结果反馈给模型。以下按不同初稿计数，不能相加当作独立新任务。')
    for d in '01':
        g=[r for r in shadow if r['design1']==d]
        print('\n选例开关',d,'，盲审给出候选的初稿',ratio(g,'proposed'),'，放宽后回放过错配的初稿',ratio(g,'proposed_cross'),'，合计错配',count(g,'proposed_cross'),'次，被接受',count(g,'proposed_escape'),'次。')
    print('\n## 真实案例和解释\n')
    print('* scikit-learn S20 要求 plot 返回同一对象。对照计划仅有一个场景，没有可交换结果。初稿传入 None。A10 普通自审用 from_predictions 构造真实对象再检查身份，从未达标变成达标。A11 仍传入 None。这次得分来自修复对象构造。')
    print('* intake 0689-000 中，按目录分隔的时间字段要产生 `*/*/*.csv`，连续字段产生 `data/*.csv`。交换两者，初稿两次都拒绝。盲审又提出可接受 `data/*`，但这丢掉了输入的固定后缀。原文引文只能证明存在这段文字，不能证明提议正确。')
    print('* 0241-000 的普通初稿检查两个不相交的框，两个坐标区间为 0.1–0.3 和 0.5–0.7。盲审只收到权重和阈值，推断应剩一个框。取消引文匹配后，看似有错配被接受，其实两个框的交并比为零，保留两个合理。该项不能当作发现真实弱断言。')
    print('* Pydantic S36 的后缀匹配题将实参记录误作需求引文。额外回放有四条有向错配记录，其中有重复布尔值。初稿都已拒绝，补充触发没有揭示弱断言。')
    print('* 0155-000 的补充回放中，另一个被接受的跨场景值用了小写 inaccessible、tag，判据对照的是类名 Inaccessible、Tag。候选名称与实际观察表达不同，不能确认是可实现的反例。')
    print('\n## 可复核范围\n')
    print('初稿终态有',count(shadow,'error'),'份、最终分支终态有',sum(count(shadow,'unavailable_final_'+b) for b in '01'),'份运行反馈不可用，均按原分母独立评分。这里计的是缓存的最后一次运行状态，可能沿用同一次超时。评分重试只用锁定版本。扫描 40 个 ID 和 33 个项目短名，唯一命中 draft.py 中通用 pytest 协议说明，无按该项目分支。静态扫描不证明不存在其他偏差。')
    print('\n复核从[实验说明](实验说明-12-22.md)、[逐题结果](逐题结果-12-22.csv)、[配对检验](配对检验-12-22.csv)、[补充回放](补充回放-12-22.csv)及[版本判定](版本与机制-12-22.json)进入。')
    print('\n北京时间',datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S'),'完成结果整理。')
if __name__=='__main__':render()
