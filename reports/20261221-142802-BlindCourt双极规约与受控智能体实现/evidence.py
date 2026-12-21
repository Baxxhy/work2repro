"""Build disclosure-safe, per-task action summaries from the protected run folders."""
from pathlib import Path
import csv,json,hashlib,re,collections
D=Path(__file__).resolve().parent
def load(f):return json.loads(f.read_text())
def summarize(stage):
    table=[]
    audit=[]
    with (D/(stage+'-12-21.csv')).open(encoding='utf-8-sig') as fh:
        rows=list(csv.DictReader(fh))
    for row in rows:
        k,mode,arm=[row[x] for x in ('task','mode','arm')]
        f=D/'.work'/k/(mode+'-'+arm+'.json')
        if not f.exists():continue
        src=load(f)
        grade=load(f.with_suffix('.grade')) if f.with_suffix('.grade').exists() else {}
        if grade:assert grade['digest']==hashlib.sha256(f.read_bytes()).hexdigest()
        actions=src.get('audit_trace',[])
        events=src['events']
        assert len(events)<=22 and len(actions)<=16
        checks=[x for x in actions if x['tool']=='run_counterfactual_probe']
        verified=[r for x in actions for r in x.get('data',{}).get('reports',[]) if x['tool']=='verify_spec_with_z3']
        v=src.get('verification',{})
        hist=src.get('metrics',{})
        codes=[]
        for x in actions:
            codes.append(x['tool']+('' if x['ok'] else '*'))
        def count(text):
            return sum(int(m[1]) for a in actions if (m:=re.search(text,a['summary'])))
        record=dict(task=k,repo=row['repo'],mode=mode,arm=arm,
            draft=int(bool(src.get('draft'))),delivered=int(bool(src.get('code'))),calls=len(events),cached=sum(int(e.get('cache',False)) for e in events),
            model_errors=sum('error' in e for e in events),steps=len(actions),
            clauses=len(src.get('partition',{}).get('must_hold',[])),unclaimed=len(v.get('residuals',[])),text_checks=len(v.get('mutations',[])),
            verification_attempts=len(verified),z3_queries_with_models=sum(bool(x['used_z3']) for x in verified),
            verified_ever=int(any(x['used_z3'] and x['is_valid'] for x in verified)),verified_final=hist.get('verified_clauses',0),
            positive_attempts=sum(x['tool']=='call_defender' for x in actions),
            negative_attempts=sum(x['tool']=='call_attacker' for x in actions),
            proposed=count(r'proposed=(\d+)'),certified=count(r'certified=(\d+)'),probe_calls=len(checks),
            probe_rows=count(r'probed (\d+) witness'),flags=count(r'over_constrained=(\d+)')+count(r'weak=(\d+)'),
            final_decisive=hist.get('executed_witnesses',0),
            edits=sum(x['tool']=='edit_test' and x['ok'] for x in actions),
            backtracks=sum(x['tool']=='update_shared_spec' and x['ok'] for x in actions),
            context_errors=sum(x['tool']=='inspect_context' and not x['ok'] for x in actions),
            rollbacks=len(src.get('rollbacks',[])),errors=sum(not x['ok'] and 'Error:' in x['summary'] for x in actions),
            blockers='|'.join(x.partition(':')[0] for x in hist.get('submit_blockers',[])),
            draft_eligible=row['draft_eligible'],initial_hit=row['initial_hit'],initial_success=row['initial_success'],strict=row['success'],revision=row['revision'])
        table.append(record)
        as_safe=lambda m:{k:v for k,v in m.items() if k!='f2p'}|{'f2p_count':len(m.get('f2p',[]))}
        audit.append(dict(task=k,mode=mode,arm=arm,sha=hashlib.sha256(f.read_bytes()).hexdigest(),steps=codes,score={j:as_safe(grade[j]) for j in ('draft','code') if j in grade}))
    return table,audit
if __name__=='__main__':
    for stage,out in [('smoke','冒烟'),('contest','对照')]:
        table,trace=summarize(stage)
        with (D/(out+'逐步核验-12-21.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator='\n');w.writeheader();w.writerows(table)
        (D/(out+'决策与评分-12-21.json')).write_text(json.dumps(trace,ensure_ascii=False,indent=1)+'\n')
        for mode in ('masked','blackbox','aware'):
            g=[x for x in table if x['mode']==mode and x['arm']=='full']
            print(stage,mode,len(g),{k:sum(bool(int(r[k])) for r in g) for k in ('draft','verified_ever','proposed','certified','probe_rows','flags','edits','backtracks','context_errors','errors','unclaimed','initial_success','strict')})
