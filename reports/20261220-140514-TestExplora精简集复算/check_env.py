from pathlib import Path as P
import json,re,csv
root=P('lite517')
summary=[]
for a in json.load(open(root/'merged.json')):
 if not a.get('replay'):continue
 k=a['task']
 d=P(a['path']).parent
 rec=dict(task=k,repo=a['repo'],replay=a['replay'])
 for side in ['base','head']:
  s=(d/(side+'.log')).read_text(errors='ignore')
  problems=set(re.findall(r"^E +(?:.*?No module named '([^']*)'|.*?(?:No such file or directory: '(java|ps)'|(Read-only file system|Using brightness shifts requires PIL|No package metadata was found|The babel data files are not available|Missing optional dependencies|Could not find the Java|PackageNotFoundError|JavaNotFoundError|not found by nbqa)))",s,re.M))
  matches=sorted({z for triple in problems for z in triple if z})
  rec[side+'_issues']=' '.join(matches)
  rec[side+'_cases']=len(a['score'][side])
  assert 'Wrote JSON report' in s
 if rec['head_issues'] or rec['base_issues']:print('check',rec)
 summary.append(rec)
print('replayed',len(summary),[x['task'] for x in summary])
with (P(__file__).parent/'回放检查-12-20.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n')
 w.writeheader();w.writerows(summary)
