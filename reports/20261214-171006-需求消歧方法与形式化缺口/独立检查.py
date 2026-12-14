"""不用 SMT，穷举可穷举的字段，并用明确列出的样点核对其余三对。"""
from pathlib import Path
from itertools import product
from collections import Counter
import operator
import json
import csv

ROOT=Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def interpret(tree,env):
    if isinstance(tree,str):
        return env[tree]
    if not isinstance(tree,list):
        return tree
    op,*args=tree
    vs=[interpret(x,env) for x in args]
    if op=='and': return all(vs)
    if op=='or': return any(vs)
    return {'implies':lambda a,b: not a or b,'not':operator.not_,
            '=':operator.eq,'>=':operator.ge,'<=':operator.le,'>':operator.gt,
            '<':operator.lt,'+':operator.add,'if':lambda a,b,c:b if a else c} [op](*vs)


def assignments(names):
    # S9 明确限定整数 0..2。其余三条的数值域是抽样，不用它证明无解。
    grids={'secret_arg':range(3),'how':range(-1,9),'result_how':range(-1,9),
           'width':[1,2,3],'legend_width':[0,1,2],'figure_width':range(1,6),
           'kind':[-1,0,1,2],'y_pred':[0,1],'y_true':[0,1]}
    for vals in product(*(grids.get(n,(False,True)) for n in names)):
        yield dict(zip(names,vals))


def permitted(p,x,with_facts):
    names=[v['name'] for v in p['variables'] if v['role']=='out']
    base,a,b=set(),set(),set()
    for y in assignments(names):
        e={**x,**y}
        if not interpret(p['common'],e): continue
        if with_facts and not all(interpret(f['constraint'],e) for f in p['facts']): continue
        val=tuple(y.values())
        base.add(val)
        if interpret(p['options'][0],e): a.add(val)
        if interpret(p['options'][1],e): b.add(val)
    return base,a,b


def test_flags(p,facts):
    flags=set()
    for x in assignments([v['name'] for v in p['variables'] if v['role']=='in']):
        if not interpret(p['domain'],x): continue
        base,a,b=permitted(p,x,facts)
        if not base: continue
        flags.add('背景可行')
        if a!=b: flags.add('原始异或')
        if not a: flags.add('甲无解')
        if not b: flags.add('乙无解')
        if not a or not b: continue
        flags.add('双方各有解')
        flags.add('均可接受' if a & b else '完全分开')
        if a-b: flags.add('仅甲接受')
        if b-a: flags.add('仅乙接受')
    return flags


def run():
    items=read('输入/对齐记录-12-14.json')
    mapping={r['id']:r['key'] for r in items}
    phi=read('输入/候选公式-12-14.json')
    zresults=read('逻辑见证-12-14.json')
    totals=Counter()
    for k,p in phi.items():
        exact=all(v['type']=='bool' or v['name']=='secret_arg' for v in p['variables'])
        for facts,stage in [(False,'事实前'),(True,'加事实后')]:
            expected={name for name,ex in zresults[k][stage]['见证'].items()
                      if ex is not None and not name.endswith('可选输出')}
            actual=test_flags(p,facts)
            assert actual==expected,(k,facts,actual^expected)
            totals['穷举' if exact else '抽样']+=1
    print('九种存在性检查与 Z3 逐项一致，两阶段合计',dict(totals))
    assert totals=={'穷举':40,'抽样':6}
    # 下面是事后挑选的语义探针，只改分析副本。没有回放项目代码。
    table=[]
    def record(id_,description,a,b,comparison):
        table.append(dict(原行=id_,情景=description,候选甲=str(a),候选乙=str(b),核查=comparison))
    p=phi[mapping['39']]
    for mode in (True,False):
        for legend in (0,1):
            x={'pyplot':mode,'width':3,'legend_width':legend}
            _,a,b=permitted(p,x,True)
            assert a=={(3,)} and b=={(3+legend,)}
            # 明确的附加假设：图例在横向额外占 L，其他宽度不变。
            ref=3 if mode else 3+legend
            record(39,str(x),3,3+legend,'简化横向布局假设下按模式组合='+str(ref))
    p=phi[mapping['54']]
    for how in range(8):
        vals=[]
        for opt in p['options']:
            vals.append(interpret(opt,{'how':how,'valid':True}))
        assert vals==[True, how>=6]
        record(54,'how='+str(how)+'，问是否接受 valid=True（加事实前）',*vals,
               '只看列举的七种模式时，前七项均在名单中。第八项需另核作用域。')
    p=phi[mapping['27']]
    for missing in (False,True):
        _,a,b=permitted(p,dict(scoring_issue=False,invalid_parameters=False,
                                missing_variables=missing),True)
        assert a=={(missing,)} and b==({(True,)} if missing else {(True,),(False,)})
        record(27,'仅切换是否缺变量='+str(missing),sorted(a),sorted(b),'输出是 raises。集合相交。')
    p=phi[mapping['68']]
    _,a,b=permitted(p,dict(provided=True,matches_doc=False),True)
    assert a=={(True,False),(True,True)} and b=={(False,False),(False,True)}
    record(68,'显式提供且内容不同于文档',sorted(a),sorted(b),
           '输出依次为 uses_supplied 和 uses_docstring，第二项在两边均未限定。')
    with (ROOT/'定向对照-12-14.csv').open('w',encoding='utf-8-sig',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(table[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    print('定向对照',len(table),'行，4 个已见案例')
    assert len(items)==100 and len(phi)==len(zresults)==23
    keys=[r for r in items if r['tier']=='open']
    print('未决分布',dict(Counter(zresults[r['key']]['加事实后']['关系'] for r in keys)))
    assert Counter(zresults[r['key']]['加事实后']['关系'] for r in keys)=={
        '存在互斥输入':5,'甲更严':4,'交叠且互不包含':1}
    assert sum(r['difference']=='1' and r['baseline']!='S' and r['trial']=='S' for r in items)==0
    assert sum(r['direct_group']=='入口' for r in items)==24
    assert sum(r['direct_group']=='入口' and r['difference']=='1' for r in items)==4


if __name__=='__main__':
    run()
