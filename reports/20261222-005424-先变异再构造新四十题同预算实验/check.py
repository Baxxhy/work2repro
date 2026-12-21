"""Offline verification only. Never edits or filters cases."""
from pathlib import Path
from collections import Counter
from plan import read
from build import generate,digest
from separate import sufficient,compile_rule,separate
import re,ast

def main():
    tests=read('冻结测试-12-22.json')
    plans=read('输入方案-12-22.json')
    ids=set(Path('sample.txt').read_text().split())
    assert set(tests)==set(plans)==ids and len(ids)==40
    assert not ids.intersection(read('exclude.json'))
    assert not ids.intersection(set().union(*read('排除来源-12-22.json').values()))
    repos={l.split()[1].split('/')[-1].split('__')[-1] for l in Path('样本分布-12-22.txt').read_text().splitlines() if not l.startswith('pool')}
    files='construct.py separate.py plan.py model.py build.py generate.py signatures.py sg_headers.py'.split()
    for f in files:
        text=Path(f).read_text()
        hits=[s for s in repos|ids if re.search(r'(?<!\w)'+re.escape(s)+r'(?!\w)',text,re.I)]
        assert not hits,(f,hits)
    print('generation code scan',len(files),'files',len(repos),'project names',len(ids),'IDs, literal hits 0')
    counts=Counter()
    for k,record in plans.items():
        if Path('.runs',k).is_dir():
            code,log=generate(Path('.runs',k),'__' in k)
            assert code==tests[k] and log==record
        assert len(record['log'])==3
        for item in record['log']:
            counts[item['status']]+=1
            if item['status']=='sat':
                c=compile_rule(item['rule'])
                assert sufficient(c,item['z3'])
                for name in item['z3']:
                    assert not sufficient(c,{s:v for s,v in item['z3'].items() if s!=name})
                assert item['model_sufficient']==sufficient(c,item['mutation'])
            else:assert item['mutation']==item['z3']
        if record['shared']:assert tests[k]['mutation']==tests[k]['z3']
        drivers=[]
        for a,req in record['requests'].items():
            assert len(req)==4 and digest(tests[k][a])==record['sha256'][a]
            assert req[2]==record['requests']['direct'][2]
            if a!='direct':assert req[:2]==record['requests']['mutation'][:2]
            try:
                module=ast.parse(tests[k][a])
                drivers.append([ast.dump(n) for n in module.body if getattr(n,'name','') in ('target','observe','accept')])
            except SyntaxError:pass
        if len(drivers)==3 and drivers[0]==drivers[1]==drivers[2]:counts['matched_ast']+=1
    print('status',sorted(counts.items()))
    print('physical model requests',sum(7+int(not r['shared']) for r in plans.values()))
    print('unreturned requests',sum(len(r.get('no_response',[])) for r in plans.values()))
    print('tasks with different conditions',sum(not r['shared'] for r in plans.values()))
    print('modules with syntax errors',sum(len(r['syntax']) for r in plans.values()))
if __name__=='__main__':main()
