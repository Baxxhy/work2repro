"""Run with the benchmark virtual environment in the isolated retry directory. Export no code or prompts."""
from finish import *
from collections import Counter
import re

def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else '-'

def controls(summary):
    return {tuple(s.split('::')[::2]) for s in summary['negative_controls']['cross_spec_firing_certs']}

def collect():
    second='--supplement' in sys.argv
    merged=root/('supplement291' if second else 'merged291')
    previous=read(orig/'eval_reports/summary.json')
    report=read(merged/'eval_reports/summary.json')
    before=controls(previous)
    after=controls(report)
    current=table(merged)
    assert len(past)==len(current)==291 and past.keys()==current.keys()
    unchanged=past.keys()-bad.keys()
    assert len(unchanged)==232 and all(past[k]==current[k] for k in unchanged)
    assert before&unchanged==after&unchanged
    assert all(bfile(merged,k).samefile(bfile(orig,k)) for k in unchanged)
    assert all((merged/P/f.name).samefile(f) for k in unchanged for f in (orig/P).glob(stem(k)+'_*.json'))
    statuses={(x['instance'],x['spec']):x for x in read(root/('supplement.json' if second else 'recovered.json'))}
    assert set(statuses)==set(bad)
    rows=[]
    for k,x in statuses.items():
        v=current[k]
        ha=digest(bfile(merged,k))
        if k in reuse and x['source']=='replay':assert ha==digest(bfile(orig,k))
        audit='-'
        if x['source']=='extra1_gen':audit='format_only_kwargs'
        elif x['source']!='replay' and v['has_certificate']:
            assert has(merged,k)
            a=read(root/'audit'/f'{stem(k)}.json')
            assert a['model']=='gpt-6-luna' and a['files'] and all(m['source_changed'] and m['original_code_verified'] for m in a['files'])
            original=old/'audit'/f'{stem(k)}.json'
            if original.exists():assert read(original)['prompt_sha256']==a['prompt_sha256']
            audit='hidden_verified_same_prompt' if (old/'audit'/f'{stem(k)}.json').exists() else 'hidden_verified'
        c=[a+'='+read(pfile(merged,k,a))['kind'] for a in arms(k) if a.startswith('control_') and pfile(merged,k,a).is_file()]
        rows.append(dict(id=k[0],spec=k[1],cause=x['cause'],source=x['source'] or '-',replay=x['replay'] or '-',hidden=audit,
            result_sha256=ha,gold=v['gold_kind'] or '-',mutant=v['mutant_kind'] or '-',controls=','.join(c) or '-',
            completed=sum(pfile(merged,k,a).is_file() for a in arms(k)),technical=','.join(x['technical']) or '-',
            scorable=int(v['valid_cert'] is not None),valid=int(v['valid_cert'] is True),detected=int(v['missed'] is False and not v['cert_broken'] and v['has_certificate']),
            fp=int(v['gold_firing'] is True and not v['cert_broken'] and v['has_certificate']),cross=int(k in after),sound=int(v['valid_cert'] is True and k not in after)))
    logstats={}
    for name in sorted(set(['regen','replay','new_replay']+[x['source'] for x in statuses.values() if x['source']]+[x['replay'] for x in statuses.values() if x['replay']])):
        z=(root/(name+'.log')).read_text(errors='replace')
        t=sorted(float(f) for f in re.findall(r'prepare \w+ ([0-9.]+)s ok=True cd /testbed && git add -A',z))
        logstats[name]=dict(git_ok=len(t),git_fail=z.count('ok=False cd /testbed && git add -A'),max_seconds=max(t,default=None),read_ok=z.count('exit=0 size='),errors=z.count('[ERROR]'))
    return dict(verified_at=ts(),original=previous['counts'],merged=report['counts'],unchanged=len(unchanged),
        original_controls_59=len(before&bad.keys()),logstats=logstats,rows=rows)
if __name__=='__main__':print(json.dumps(collect(),ensure_ascii=False))
