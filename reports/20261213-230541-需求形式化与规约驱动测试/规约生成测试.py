"""运行 python3 规约生成测试.py。手写候选规约，穷举有限域，自动选择区分输入。"""
from collections import Counter
from itertools import product
import json

# 初始需求：从整数序列中返回全部正数，顺序不限。重复值如何处理尚待确认。
def positives(x):
    return tuple(i for i in x if i > 0)

def keep(x, y):
    return Counter(y) == Counter(positives(x))

def unique(x, y):
    return set(y) == set(positives(x)) and len(y) == len(set(y))

def common(x, y):
    # 两种解释都要求的必要条件，不主张它刻画了全部允许行为。
    return set(y) == set(positives(x))

def ordered(x, y):
    return y == positives(x)

def only_positive(x, y):
    return all(i > 0 and i in x for i in y)

def generate():
    domain = [v for n in range(4) for v in product((-1, 0, 1, 2), repeat=n)]
    pairs = [(x, y) for x in domain for y in domain]
    goals = {
        '遗漏正数': lambda x,y: only_positive(x,y) and not common(x,y),
        '丢掉重复项': lambda x,y: unique(x,y) and not keep(x,y),
        '误拒合法乱序': lambda x,y: keep(x,y) and not ordered(x,y),
        '纳入零': lambda x,y: 0 in x and y == tuple(i for i in x if i >= 0),
        '保留负数': lambda x,y: any(i < 0 for i in x) and y == x and 0 not in x,
    }
    witnesses = {k: next((x,y) for x,y in pairs if test(x,y)) for k,test in goals.items()}
    assert all(common(x,y) for x,y in pairs if keep(x,y) or unique(x,y))
    cases = list(dict.fromkeys(x for x,y in witnesses.values()))
    cases.append(())
    return len(domain), witnesses, cases

def run():
    size, witnesses, cases = generate()
    # 澄清后的需求假定明确保留重复值，允许任意顺序。这一假设由示例作者给出。
    implementations = {
        '合规_原序': positives,
        '合规_逆序': lambda x: positives(x)[::-1],
        '违规_返回空': lambda x: (),
        '违规_去重': lambda x: tuple(dict.fromkeys(positives(x))),
        '违规_含零': lambda x: tuple(i for i in x if i >= 0),
        '违规_含负数': lambda x: tuple(i for i in x if i != 0),
    }
    checks = {'只查来源和正数': only_positive,'未澄清时的集合检查': common,
              '澄清后多重集检查': keep, '强制原序': ordered}
    failures = {key: {name: [x for x in cases if not check(x, impl(x))]
                      for name, impl in implementations.items()} for key, check in checks.items()}
    assert [bool(v) for v in failures['澄清后多重集检查'].values()] == [False,False,True,True,True,True]
    assert not failures['只查来源和正数']['违规_返回空']
    assert not failures['未澄清时的集合检查']['违规_去重']
    assert failures['强制原序']['合规_逆序']
    return {'候选序列数':size, '输入输出对数':size**2, '区分见证_输入与假设输出':witnesses,
            '生成的测试输入':cases, '各检查拒绝实现的输入_空表示全通过':failures}

if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
