"""Solve for actual construction indices, with the same budget as the model's proposal."""
import ast
import itertools
import math
import operator
import z3 as z

def expression(source, row):
    """Compile the model's tiny Boolean language, without eval."""
    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, bool):
            return n.value
        if isinstance(n, ast.Name) and n.id.startswith('x') and n.id[1:].isdigit():
            return row[int(n.id[1:])]
        if isinstance(n, ast.UnaryOp):
            return {ast.Not:z.Not, ast.USub:operator.neg}[type(n.op)](walk(n.operand))
        if isinstance(n, ast.BoolOp):
            return (z.And if isinstance(n.op, ast.And) else z.Or)(*[walk(x) for x in n.values])
        if isinstance(n, ast.Compare):
            ops={ast.Eq:operator.eq, ast.NotEq:operator.ne, ast.Lt:operator.lt, ast.LtE:operator.le,
                 ast.Gt:operator.gt, ast.GtE:operator.ge}
            terms=[walk(x) for x in [n.left,*n.comparators]]
            return z.And(*[ops[type(op)](terms[i],terms[i+1]) for i,op in enumerate(n.ops)])
        raise ValueError(type(n).__name__)
    return z.And(walk(ast.parse(str(source).strip(),mode='eval').body))

def separates(rule,row):
    guard,good,bad=(expression(rule[k],row) for k in ['guard','original','mutated'])
    return z.And(guard,z.Xor(good,bad))

def normalize(raw,sizes):
    """Same deterministic padding for both selectors. Count and publish every repair."""
    count=min(3,math.prod(sizes))
    valid=[]
    for p in raw:
        if (isinstance(p,(list,tuple)) and len(p)==len(sizes) and list(p) not in valid
                and all(type(x)==int and 0<=x<n for x,n in zip(p,sizes))):
            valid.append(list(p))
    valid=valid[:count]
    missing=count-len(valid)
    for p in itertools.product(*(range(n) for n in sizes)):
        if len(valid)>=count:break
        if list(p) not in valid:valid.append(list(p))
    return valid,missing

def coverage(rules,rows):
    return [i for i,r in enumerate(rules) if any(z.is_true(z.simplify(separates(r,row))) for row in rows)]

def solve(sizes,proposal,mutants):
    x=[[z.Int(f'x{i}_{j}') for j in range(len(sizes))] for i in range(len(proposal))]
    solver=z.Optimize()
    solver.set(timeout=6000)
    for row in x:
        for u,n in zip(row,sizes):
            solver.add(u>=0,u<n)
    for a,b in itertools.combinations(x,2):
        solver.add(z.Or(*[u!=v for u,v in zip(a,b)]))
    valid,goals,errors=[],[],[]
    for i,rule in enumerate(mutants):
        try:
            goals.append(z.Or(*[separates(rule,row) for row in x]))
            valid.append(rule)
        except Exception as exc:
            errors.append([i,str(exc)[:120]])
    info=dict(valid=valid,errors=errors)
    if not goals:return proposal,dict(info,status='no_formulas')
    solver.maximize(z.Sum(*[z.If(g,1,0) for g in goals]))
    solver.minimize(z.Sum(*[z.If(u==v,0,1) for row,old in zip(x,proposal) for u,v in zip(row,old)]))
    status=solver.check()
    if status!=z.sat:return proposal,dict(info,status=str(status))
    m=solver.model()
    new=[[m.eval(u).as_long() for u in row] for row in x]
    if len(coverage(valid,new))<=len(coverage(valid,proposal)):new=proposal
    return new,dict(info,status='sat')
