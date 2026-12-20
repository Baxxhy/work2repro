"""Synthetic regression tests of the generic decision procedure, never fed to generation."""
from logic import choose,flat,parse_expr,value
import ast
def check(d,g,b,a='b0',match=True):
 return choose(['b0','b1','b2'],a,'b0',dict(D=d,G=g,B=b,match=match))
s,i=check('b2','b1','not b1')
assert i['fp'] and i['fn'] and i['status']=='repaired'
assert i['different']['direct'] and i['different']['rule']
s,i=check('True','b0','not b0')
assert i['status']=='verified' and s['formal']=='b0'
assert check('True','b0','b1')[1]['status']=='conflict'
assert check('False','b0','b1')[1]['status']=='incomplete'
assert check('True','b0','b1',match=False)[1]['status']=='no_evidence'
for f in ['b0 or b1','b0 and not b0','True']:
 assert not flat(parse_expr(f,['b0','b1']))
for f in ['__import__("sys")','b0+b1','b0.__class__','unknown','1']:
 try:parse_expr(f,['b0','b1'])
 except ValueError:continue
 raise AssertionError(f)
print("logic regression checks passed")
