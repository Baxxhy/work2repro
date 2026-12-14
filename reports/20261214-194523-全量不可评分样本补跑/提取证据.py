from finish import *
import re,csv
from collections import Counter
summary=[]
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else ''
assert {k for k in past if past[k]['valid_cert'] is None}==set(bad)
for k,x in bad.items():
    f=bfile(orig,k);v=past[k]
    if x['cause']=='astropy_fset':assert 'test_comparison' in k[0]
    if x['cause']=='pandas_private_api':assert 'test_merge_antijoin' in k[0]
    a={'id':k[0],'spec':k[1],'project':k[0].split('.')[0],'cause':x['cause'],'action':x['route'],'has_test':int(v['has_certificate']),'gold':v['gold_kind'] or '-','mutant':v['mutant_kind'] or '-','baseline_sha256':digest(f),'expected_runs':len(arms(k))}
    if x['route']=='replay':
        assert bfile(root/'replay',k).read_bytes()==f.read_bytes()
    detail=''
    if x['cause']=='no_parsed_submission':
        raw=read(f)['raw_output']; commands=[]
        for l in raw.splitlines():
            try:i=json.loads(l).get('item',{})
            except ValueError:continue
            if i.get('type')=='command_execution' and i.get('exit_code')==0 and 'eval_output.json' in i.get('command','') and 'certificates' in i.get('command',''):
                commands.append(i)
        detail='observed_json_command' if commands else ('file_change_and_parse_error_window' if k[1]=='S12' else 'agent_claim_only')
    if x['cause']=='missing_replay':
        assert not list((orig/P).glob(stem(k)+'_*.json'))
        detail='no_arms_instance_timeout_in_log'
    a['note']=detail
    summary.append(a)
print(json.dumps(summary))
