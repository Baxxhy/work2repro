"""复核固定候选，含量词检查。需要 Python 3 和 z3-solver，任何 unknown 均中断。"""
import csv
import json
import operator
from collections import Counter
from pathlib import Path

import z3 as z

ROOT = Path(__file__).resolve().parent
BASE = ROOT / '输入'
SORTS = {'real': z.Real, 'int': z.Int, 'bool': z.Bool}
OPS = {'and': z.And, 'or': z.Or, 'not': z.Not, 'implies': z.Implies,
       'if': z.If, '=': operator.eq, '<=': operator.le, '>=': operator.ge,
       '>': operator.gt, '<': operator.lt, '+': operator.add}
LABEL = {'open': '仍有分歧', 'internal': '恒真亦删除', 'converged': '事实下等价',
         'evidence': '据内容删除', 'fallback': '回退', 'single': '单候选', 'equiv': '等价',
         'equivalent': '等价'}


def read(name):
    return json.loads((BASE / name).read_text(encoding='utf-8'))


def solve(phi, variables):
    solver = z.Solver()
    solver.set(timeout=15000)
    solver.add(phi)
    answer = solver.check()
    if answer == z.unknown:
        raise RuntimeError(solver.reason_unknown())
    if answer == z.unsat:
        return None
    model = solver.model()
    return {str(x): str(model.eval(x, model_completion=True)) for x in variables}


def inspect(record, with_facts):
    vs = record['variables']
    symbols = {v['name']: SORTS[v['type']](v['name']) for v in vs}
    xs, ys = [[symbols[v['name']] for v in vs if v['role'] == role]
              for role in ('in', 'out')]
    assert ys and len(xs) + len(ys) == len(symbols) == len(vs)

    def parse(t):
        if isinstance(t, str):
            return symbols[t]
        if type(t) == bool:
            return z.BoolVal(t)
        if type(t) == int:
            return z.IntVal(t)
        if isinstance(t, list):
            return OPS[t[0]](*(parse(v) for v in t[1:]))
        raise ValueError(t)

    d = parse(record['domain'])
    b = z.And(parse(record['common']), *[parse(f['constraint']) for f in record['facts'] if with_facts])
    p, q = (z.And(b, parse(o)) for o in record['options'])
    feasible = z.And(d, z.Exists(ys, b))
    left, right = z.Exists(ys, p), z.Exists(ys, q)
    joint = z.And(d, left, right)
    probes = {
        '背景可行': (feasible, xs),
        '原始异或': (z.And(d, z.Xor(p, q)), xs + ys),
        '甲无解': (z.And(feasible, z.Not(left)), xs),
        '乙无解': (z.And(feasible, z.Not(right)), xs),
        '双方各有解': (joint, xs),
        '完全分开': (z.And(joint, z.Not(z.Exists(ys, z.And(p, q)))), xs),
        '均可接受': (z.And(d, p, q), xs + ys),
        '仅甲接受': (z.And(joint, p, z.Not(q)), xs + ys),
        '仅乙接受': (z.And(joint, q, z.Not(p)), xs + ys)
    }
    w = {name: solve(*query) for name, query in probes.items()}
    yes = lambda k: w[k] is not None  # 没有显式输入的任务以 {} 表示满足
    assert yes('背景可行')
    if yes('完全分开'):
        fixed = [x == z.BoolVal(w['完全分开'][str(x)] == 'True') if z.is_bool(x)
                 else x == z.RealVal(w['完全分开'][str(x)]) for x in xs]
        for name, f in [('甲可选输出', p), ('乙可选输出', q)]:
            w[name] = solve(z.And(d, *fixed, f), ys)
            assert yes(name)
        assert solve(z.And(d, *fixed, p, q), ys) is None
    if not yes('双方各有解'):
        relation = '无共同可行输入'
    elif yes('完全分开'):
        relation = '存在互斥输入'
    elif yes('仅甲接受') and yes('仅乙接受'):
        relation = '交叠且互不包含'
    elif yes('仅甲接受'):
        relation = '乙更严'
    elif yes('仅乙接受'):
        relation = '甲更严'
    else:
        relation = '共同域等价'
    voids = [i for i, label in enumerate(['甲无解', '乙无解']) if yes(label)]
    assert yes('原始异或') or not yes('完全分开')
    return {'关系': relation, '有空缺的候选': voids, '见证': w}


def write_csv(name, rows):
    with (ROOT / name).open('w', newline='', encoding='utf-8-sig') as h:
        writer = csv.DictWriter(h, fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    records = read('对齐记录-12-14.json')
    formulas = read('候选公式-12-14.json')
    assert len(records) == len({r['key'] for r in records}) == 100
    assert {r['key'] for r in records if r['difference'] == '1'} == set(formulas)
    details, rows = {}, []
    for r in records:
        key = r['key']
        assert (r['direct_group'] == '达标') == (r['baseline'] == 'S')
        assert r['test_hash_checked'] == (r['baseline'] != 'S')
        item = dict(旧配对行=r['id'], 规格ID=key, 项目=r['project'].split('__')[-1],
                    直出排查项=r['direct_group'], 直出=r['baseline'], 行为差异版=r['trial'],
                    原流程=LABEL[r['tier']], 事实前空缺='', 事实前共同域='', 加事实后空缺='',
                    加事实后共同域='', 原直出记录=r['direct_note'], 原配对备注=r['note'])
        if key in formulas:
            a, b = [inspect(formulas[key], v) for v in (False, True)]
            assert a['见证']['原始异或'] is not None
            ctrl = r['controls']
            for stage, control in [(a, 'neutral'), (b, 'full')]:
                remaining = [i for i in range(2) if i not in stage['有空缺的候选']]
                assert ctrl[control] == [remaining, int(len(remaining) == 2 and
                    stage['见证']['原始异或'] is not None)], key
            assert (ctrl['neutral'] != ctrl['full']) == (r['tier'] in ('evidence','converged'))
            details[key] = {'事实前': a, '加事实后': b}
            item.update(事实前空缺=int(bool(a['有空缺的候选'])), 事实前共同域=a['关系'],
                        加事实后空缺=int(bool(b['有空缺的候选'])), 加事实后共同域=b['关系'])
            print(r['id'], item['项目'], key.split('_')[-1], item['原流程'],
                  item['事实前空缺'], a['关系'], item['加事实后空缺'], b['关系'])
        rows.append(item)
    assert len(details) == 23
    write_csv('逐条诊断-12-14.csv', rows)
    (ROOT / '逻辑见证-12-14.json').write_text(json.dumps(details, ensure_ascii=False, indent=2)+'\n')
    stats = []
    for proj in sorted({r['项目'] for r in rows}) + ['合计']:
        group = [r for r in rows if r['项目'] == proj or proj == '合计']
        diff = [r for r in group if r['事实前共同域']]
        opened = [r for r in diff if r['原流程'] == '仍有分歧']
        stats.append(dict(项目=proj, 规格=len(group), 直出达标=sum(r['直出']=='S' for r in group),
            行为差异达标=sum(r['行为差异版']=='S' for r in group), 公式分歧=len(diff),
            事实前有空缺=sum(r['事实前空缺'] for r in diff),
            事实前存在互斥输入=sum(r['事实前共同域']=='存在互斥输入' for r in diff),
            证据内容改变结果=sum(r['原流程'] in ('据内容删除','事实下等价') for r in diff),
            证据后未决=len(opened), 未决且存在互斥输入=sum(r['加事实后共同域']=='存在互斥输入' for r in opened),
            入口排查=sum(r['直出排查项']=='入口' for r in group),
            入口排查且有分歧=sum(r['直出排查项']=='入口' for r in diff),
            分歧直出达标=sum(r['直出']=='S' for r in diff),
            分歧行为差异达标=sum(r['行为差异版']=='S' for r in diff),
            分歧新增达标=sum(r['直出']!='S' and r['行为差异版']=='S' for r in diff)))
    write_csv('项目分布-12-14.csv', stats)
    print(stats[-1])
    print('分歧', Counter((r['事实前空缺'],r['事实前共同域']) for r in rows if r['事实前共同域']))
    print('未决',Counter(r['加事实后共同域'] for r in rows if r['原流程']=='仍有分歧'))
    print('Z3', z.get_version_string())


if __name__ == '__main__':
    main()
