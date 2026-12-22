from status import *
from statistics import median
from collections import Counter
rows=[]
for f in d.glob('baseline_output/*/*.json'):
 t=load(f)
 if not t['attempts']:continue
 cnt=Counter()
 for line in t['raw_output'].splitlines():
    try:v=json.loads(line)
    except ValueError: continue
    a=v.get('item',{})
    if v.get('type')!='item.completed' or a.get('type')!='command_execution':continue
    txt=a.get('aggregated_output','') or ''
    cnt['shell']+=1
    cnt['missing_rg']+=int('rg: command not found' in txt)
    cnt['chars']+=len(txt)
    cnt['large']+=int(len(txt)>10000)
    cnt['failed']+=int(a.get('exit_code')!=0)
    cnt['build']+=int('ninja:' in txt or 'meson-python' in txt)
 m=t['cost']
 rows.append(dict(task=f.stem,cached=m['cached_input_tokens'],total=m['input_tokens'],fresh=m['input_tokens']-m['cached_input_tokens'],out=m['output_tokens'],cert=int(bool(t['certificates'])),**cnt))
print(len(rows))
for k in ['shell','missing_rg','chars','large','failed','build','fresh','total','out']:
 v=[r.get(k,0) for r in rows]
 print(k,sum(v),sum(bool(x) for x in v),median(v),max(v))
print('top',[(r['task'][:14],r['task'][-4:],r['total'],r['fresh'],r['out'],r['shell']) for r in sorted(rows,key=lambda x:-x['fresh'])[:3]])
print('repeat',sum(len(load(f)['attempts'])>1 for f in d.glob('baseline_output/*/*.json')))
old=P((o/'output/latest_run.txt').read_text().strip())
for name in ['total','fresh','cached','out','shell']:
 a=[];b=[]
 for r in rows:
    t=load(old/'baseline_output/local_codex_gpt-6-luna'/(r['task']+'.json'))
    m=t['cost']
    a.append(dict(total=m['input_tokens'],fresh=m['input_tokens']-m['cached_input_tokens'],cached=m['cached_input_tokens'],out=m['output_tokens'],shell=sum(x['steps'].get('tool_calls',0) for x in t['attempts']))[name]);b.append(r[name])
 print(name,sum(a),sum(b),round(100*(sum(b)/sum(a)-1),2),sum(x>y for x,y in zip(b,a)))
