"""Finite observation verification and one repair round. No gold or mutant inputs."""
from pathlib import Path
import json
from z3 import Solver, Int, Or, sat, unsat

PROMPT="""Plan executable tests for ONLY this requirement. You have no implementation.
Return JSON only {"entry":"public target or uncertain","cases":[{"setup":"concrete valid inputs and prestate","rule":"requirement quote","observe":"actual public result or event","allowed":["one legal observable outcome"],"forbidden":["one plausible violation observable at this input"],"accept":["observable outcomes your check accepts"]}]}.
Use 2 to 5 distinct scenarios. Include boundary or contrast cases. Each outcome is a short string token. Use exactly the same token for indistinguishable observations. Include alternatives when legal. Never require unspecified details. If a forbidden outcome cannot be justified use [] and mark the uncertainty. Do not invent APIs or reuse this JSON as executable code."""
def verify(plan):
    rows=[]
    if not isinstance(plan,dict) or not isinstance(plan.get("cases"),list) or not 2<=len(plan["cases"])<=5:
        return ['need 2-5 cases']
    for i,c in enumerate(plan['cases']):
        try:
            if not all(isinstance(c[k],str) and c[k].strip() for k in ('setup','rule','observe')): raise ValueError()
            g,b,a=[c[k] for k in ('allowed','forbidden','accept')]
            if not all(isinstance(r,list) and len(r)<=20 and all(isinstance(v,str) and v for v in r) for r in (g,b,a)): raise ValueError()
            if not g or not b: rows.append([i,'insufficient evidence for both outcomes']);continue
            words=sorted(set(g+b+a))
            y=Int('y')
            def member(lst):return Or(*[y==words.index(v) for v in lst])
            for name,p,q in [('observation collision',member(g),member(b)),('false rejection',member(g),~member(a)),('missed violation',member(b),member(a))]:
                s=Solver();s.set(timeout=500);s.add(p,q)
                result=s.check()
                if result==sat: rows.append([i,name,words[s.model()[y].as_long()]])
                elif result!=unsat: rows.append([i,'unknown'])
        except (KeyError,ValueError,TypeError):rows.append([i,'invalid fields'])
    return rows

def augment(cli,model,prompt,spec,stem,arm):
    from isolated import ask
    dest=Path(__file__).resolve().parent/'decisions'/stem
    dest.mkdir(parents=True,exist_ok=True)
    assert model=='gpt-6-luna'
    if arm=='direct':return prompt
    data={'requirement':spec['text']}
    trace=[]
    for step in range(2):
        try:
            plan=json.loads(ask(cli,model,PROMPT+(' Revise using feedback. Preserve justified requirements, do not manufacture labels.' if step else ''),data))
            issues=verify(plan)
            trace.append(dict(plan=plan,issues=issues))
            data.update(previous=plan,feedback=issues if arm=='formal' else 'Recheck coverage, observability and assertion strength yourself.')
        except Exception as error:
            trace.append(dict(error=type(error).__name__))
            break
    (dest/'audit.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2))
    good=[r for r in trace if 'plan' in r]
    if not good:return prompt
    r=good[-1]
    suffix='\nAdvisory test plan, not implementation truth. Resolve API using repository declarations. Implement justified cases with checkable observations. Exercise your actual tests and repair if possible. Never swallow unrelated setup errors.\n'
    if arm=='formal' and r['issues']:suffix+='Unresolved obligations: '+json.dumps(r['issues'])+'; fix or omit unsupported assertions.\n'
    return prompt+suffix+json.dumps(r['plan'],ensure_ascii=False)
