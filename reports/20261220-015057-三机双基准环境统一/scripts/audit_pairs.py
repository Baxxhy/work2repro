"""Read finished JSON and gzip only. Preserve missing targets and non-target errors."""
from pathlib import Path
import os,gzip,json,re,sys,csv,hashlib
from collections import Counter
home=Path.home()/'Baxxhy/BugReproduce'
def load(p):return json.loads(p.read_text())
def parse(i,s):
 s=re.sub(r'\x1b\[[\d;]*m','',s)
 fail=set();passed=set()
 if i.startswith('django__'):
  s=re.sub(r'(\.\.\. )(?=test\w+ \([^\n)]+\))',r'\1\n',s)
  for chunk in re.split(r'(?m)(?=^test\w+ \([^)\n]+\))',s):
   name=re.match(r'^(test\w+ \([^)\n]+\))',chunk)
   if not name:continue
   body=chunk.split('\n======')[0]
   if re.search(r'(?m)(?:\.\.\. |^)ok\s*$',body):
    passed.add(name[1])
    doc=body.splitlines()
    if len(doc)>1 and doc[1].endswith(' ... ok'):passed.add(doc[1][:-7].strip())
  for name,desc in re.findall(r'(?m)^(?:FAIL|ERROR): (test\w+ \([^)\n]+\))[^\n]*\n([^\n]*)',s):
   fail.add(name)
   if desc and not desc.startswith('---'):fail.add(desc.strip())
 elif i.startswith('sympy__'):
  for name,code in re.findall(r'(?m)^(test\w+) +(ok|F|E)(?:\s|$)',s):
   (passed if code=='ok' else fail).add(name)
  fail.update(re.findall(r'(?m)^_+ .*?\.py:(test\w+) _+',s))
 else:
  for name,status in re.findall(r'(?m)^(\S+\.py::[^\n]+?) +(PASSED|FAILED|ERROR)(?: +\[.*?\])? *$',s):
   (passed if status=='PASSED' else fail).add(re.sub(r' <- [^\n]+\.py$', '', name.strip()))
  for status,name in re.findall(r'(?m)^(PASSED|FAILED|ERROR) (\S+\.py::[^\n]+)$',s):
   name=name.split(' - ',1)[0].strip()
   (passed if status=='PASSED' else fail).add(name)
 return fail,passed-fail
manifest=json.loads(Path("targets.json").read_text())
def targets(ds,x):
 entry=manifest[ds+'_'+x['instance_id']]
 for key,digest in entry['hashes'].items():
  if hashlib.sha256(x[key].encode()).hexdigest()!=digest:raise ValueError((x['instance_id'],key))
 return set(entry['names'])
def assess(p,x):
 d=load(p);id=d['id']
 expected=targets(d["ds"],x)
 result=dict(id=id,ds=d['ds'],source=p.parent.name,status='incomplete',image=d.get('image',''),start=d['start'],before=None,after=None,targets=len(expected),matched=[],missing=[],remaining_failures=[],sha={})
 for k in ('before','after'):
  if k not in d:return result
  result[k]=d[k][0]
  raw=gzip.open(p.with_suffix('.'+k+'.gz'),'rb').read()
  result['sha'][k]=hashlib.sha256(raw).hexdigest()
  bad,good=parse(id,raw.decode(errors='replace'))
  if k=='before':failed=bad;before_passed=good
  else:result['remaining_failures']=sorted(bad)
 result['before_failed']=sorted(failed)
 result['before_passed_targets']=sorted(expected&before_passed)
 result['after_passed_targets']=sorted(expected&good)
 transitions=failed&good
 if d['ds']=='swt':
  hits=transitions&expected
  result['missing']=sorted(expected-hits)
 else:
  hits={z for z in transitions if z.split('::')[-1].split('[')[0].split(' ')[0] in expected}
 result['matched']=sorted(hits)
 result['transitions']=sorted(transitions)
 if d.get('cleanup'):status='cleanup_error'
 elif result['before'] in (124,137) or result['after'] in (124,137):status='timeout'
 elif not expected:status='review_targets'
 elif not hits:status='no_target_transition'
 elif result['missing'] and set(result['missing'])==set(result['before_passed_targets']) and expected==set(result['after_passed_targets']) and result['before']==1 and result['after']==0 and not result['remaining_failures']:status='partial_prepassed'
 elif result['missing']:status='partial_targets'
 elif result['before']!=1 or result['after']!=0 or result['remaining_failures']:status='target_with_other_errors'
 else:status='target_transition'
 result['status']=status
 return result
def save(path,rows):
 f=Path(path+'.'+str(os.getpid())+'.tmp')
 f.write_text(json.dumps(rows,sort_keys=True,indent=1))
 f.replace(path)
def main(host):
 rows={};all_trials=[]
 for ds,file in [('swt','brt6/data/official/swt276_official_eval.json'),('tdd','brt6/Tait/data/tdd/official.json' if host=='local' else 'TDD-Bench-Verified/TDD_Bench.json')]:
  for item in load(home/file):
   targets(ds,item)
   rows[(ds,item['instance_id'])]=item
 assert len(rows)==725
 for folder in [Path('pairs'),*sorted(Path('.').glob('retry_*')),Path('precise'),Path('focused'),Path('normalized'),Path('pinned'),Path('appcheck'),Path('mplcheck'),Path('edge'),Path('ordercheck'),Path('pygcheck'),Path('importcheck'),Path('pdfverify')]:
  if not folder.is_dir() or folder.name=='retry_mpl':continue
  for p in folder.glob('*.json'):
   info=load(p)
   if info.get("independent"):continue
   all_trials.append(assess(p,rows[info['ds'],info['id']]))
 latest={(d['ds'],d['id']):d for d in sorted(all_trials,key=lambda x:(x['source']=='pdfverify',x['source']=='importcheck',x['source']=='pygcheck',x['source']=='ordercheck',x['source']=='edge',x['source']=='mplcheck',x['source']=='appcheck',x['source']=='pinned',x['source']=='normalized',x['source']=='focused',x['source']=='precise',x['source']!='pairs',x['start']))}
 print(host,len(latest),Counter(x['status'] for x in latest.values()))
 for t in list(x for x in latest.values() if x['status']!='target_transition')[:18]:
  print(t['ds'],t['id'],t['status'],t['before'],t['after'],str(t['missing'])[:90])
 save('trial_review.json',all_trials)
 save('latest_review.json',list(latest.values()))
if __name__=='__main__':main(sys.argv[1])
