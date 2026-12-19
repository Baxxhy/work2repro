import json,re,csv,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path('../native-full291-retry59-1214/supplement291/baseline_output/local_codex_gpt-6-luna')
def get(k):
 obj=json.loads((root/(k+'.json')).read_text())
 cmds=[]
 for at in obj['attempts']:
  for l in at['raw_output'].splitlines():
   try:r=json.loads(l)
   except ValueError:continue
   if not isinstance(r,dict) or r.get('type')!='item.completed':continue
   x=r.get('item',{})
   if x.get('type')=='command_execution':cmds.append((x.get('command',''),x.get('exit_code')))
 run=[(c,e) for c,e in cmds if re.search(r'(?:^|[\s/;\x27"])(?:python(?:3(?:\.\d+)?)?|pytest)\s',c) and not re.search(r'\b(?:grep|rg|sed|cat|head|tail|find)\s',c.split('<<')[0])]
 test=[e for c,e in run if 'check_case(' in c and 'build_cases(' in c]
 return [k,len(obj['attempts']),len(cmds),len(run),len(test),int(any(e==0 for e in test)),int(any(e not in [0,None] for e in test)),int(any(e not in [0,None] and 0 in test[i+1:] for i,e in enumerate(test)))]
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['key','attempts','completed','python_or_pytest','harness_text','success','failure','failure_then_success'])
with ThreadPoolExecutor(3) as ex:
 for row in ex.map(get,[r['instance']+'_'+r['spec'] for r in csv.DictReader(open('直出全量-12-20.csv'))]):
  w.writerow(row);sys.stdout.flush()
