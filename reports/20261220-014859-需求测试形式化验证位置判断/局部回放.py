"""Three targeted diagnostics. Only the method under study is varied, in memory."""
import csv
import inspect
import textwrap
from pathlib import Path
import astropy
import seaborn
import z3
from astropy.io.fits import Header
from seaborn.objects import Plot

ROOT = Path(__file__).resolve().parent
assert (astropy.__version__, seaborn.__version__) == ('7.2.0', '0.13.2')
out = []


def change(fn, old, new):
    # Only local installed open-source functions and literal edits below.
    src = textwrap.dedent(inspect.getsource(fn))
    assert src.count(old) == 1
    ns = dict(fn.__globals__)
    exec('from __future__ import annotations\n' + src.replace(old, new), ns)
    return ns[fn.__name__]


def record(n, name, cases, check, good, bad):
    def rejected(fn):
        return [i+1 for i, args in enumerate(cases) if not check(fn, *args)]
    a, b = rejected(good), rejected(bad)
    assert not a, (name, a)
    out.append([n, name, len(cases), len(a), len(b), ' '.join(map(str, b)) or '-'])


def solve(*constraints):
    s = z3.Solver()
    s.add(*constraints)
    if s.check() == z3.unsat:
        return None
    return s.model()


def get_trial():
    # n4. Reconstruct the 16 inputs from the archived test. Keep assertion fixed.
    original = [([(k,v)],k,None) for k,v in [('SIMPLE',True), ('OBJECT','M31'), ('NAXIS',0),
                ('EXPTIME',1.25), ('COMPLEX',1+2j), ('UNDEF',None)]]
    original.append(([('OBJECT','M31')], 'object', None))
    original += [([], 'ABSENT', v) for v in [None,'fallback',0,False,1+2j,[]]]
    original += [([('DUP',1),('DUP',2)],'DUP',None), ([('BIT',False)],'BIT',None),
                 ([('NUMBER',3)],'MISSING','via keyword')]
    def check(fn, pairs, key, default):
        h = Header(pairs)
        return fn(h, key, default) == (h[key] if key in h else default)
    # Restrict to the existing UNDEF fixture. 0/1 encode None/'fallback'.
    h = Header(original[5][0])
    assert 'UNDEF' in h and h['UNDEF'] is None
    value, default = z3.Ints('value default')
    rule = [value==0, z3.Or(default==0, default==1), value!=default]
    assert solve(*rule, default==0) is None
    picked = [None,'fallback'][solve(*rule)[default].as_long()]
    assert picked == 'fallback'
    bad = change(Header.get,'return self[key]', 'value = self[key]\n        return default if value is None else value')
    for label,d in [('原组合',None),('简单哨兵','fallback'),('约束求解',picked)]:
        cases = list(original)
        cases[5] = (cases[5][0], 'UNDEF', d)
        record(4, label, cases, check, Header.get, bad)


def count_trial():
    # n7. This is an upper bound with known mapping, not an inference from the NL.
    cases = [(h,k) for h in [{},{'PRESENT':1,'OTHER':2}] for k in
             ['MISSING_KEY','missing_key','KEYWORD.WITH.DOTS','A_KEYWORD_NAME_LONGER_THAN_EIGHT_CHARS']]
    def check(cls, data, key):
        h = cls(data)
        assert key not in h
        try:
            getattr(h, method)(key)
        except KeyError:
            return True
        return False
    class Broken(Header):
        count = change(Header.count, 'raise KeyError(f"Keyword {keyword!r} not found.")', 'return 0')
    for method in ['__getitem__','count']:
        record(7, method, cases, check, Header, Broken)


def pair_trial():
    # n22. Keep original oracle: require ValueError only under the specified guard.
    bad = change(Plot.pair, 'len(axes["x"]) != len(axes["y"])',
                 'abs(len(axes["x"]) - len(axes["y"])) == 1')
    def check(fn, a, b, cross):
        data = {k:[i,i+1] for i,k in zip([1,3,5], 'abc'[:max(2,a,b)])}
        p = Plot(data)
        need = not cross and a != b
        try:
            fn(p, x=list(data)[:a], y=list(data)[:b], cross=cross)
        except ValueError:
            return True
        return not need
    a,b = z3.Ints('xlen ylen')
    # Explore unequal lengths beyond the nearest unequal pair, bounded to 3.
    uneven = [a>b, b>=1, a-b>1]
    assert solve(*uneven, a<=2) is None
    m = solve(*uneven, a<=3)
    pair = (m[a].as_long(), m[b].as_long())
    assert pair == (3,1)
    for label,(x,y) in [('只覆盖不等条件',(2,1)), ('简单取极值',(3,1)), ('约束求解',pair)]:
        record(22, label, [(x,y,False),(2,2,False),(2,1,True)], check, Plot.pair, bad)


if __name__=='__main__':
    get_trial()
    count_trial()
    pair_trial()
    print(astropy.__version__, seaborn.__version__, z3.get_version_string())
    with (ROOT/'最小回放-12-20.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['旧标号','条件','输入数','正确版拒绝数','改动版拒绝数','拒绝序号从1开始'])
        w.writerows(out)
    for row in out:
        print(row)
