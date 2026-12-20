"""Verify six pilot artifacts and export only labels and hashes."""
import csv,json,hashlib
from pathlib import Path as P
def read(p):return json.loads(P(p).read_text())
q=read('queue.json')
for is_sg in (True,False):
 sub=[v for k,v in q.items() if ('__' in k)==is_sg]
 print('SG' if is_sg else 'TE',len(sub),len(set(sub)))
rows=[];audit={}
for k in list(q)[:6]:
 f=P('.work')/k
 d=read(f/'done.json')
 assert d['task']==k and d['model']=='gpt-6-luna'
 assert read(f/'frozen.json')['sha256']==d['accepted_sha']==hashlib.sha256((f/'acceptance.py').read_bytes()).hexdigest()
 v=read(f/'evaluation.json')
 z={'done':d,'responses':{m:len(list(f.glob(m+'-*.json'))) for m in ('blind','author','refine')}}
 if '__' in k:
  assert all(len(a)==d['cases'] and all(t[0] in ('pass','reject','error') for t in a) for a in v.values())
  z['labels']=v
 else:
  b,h=[v[side]['final'] for side in ('base','head')]
  assert all(not x['collection'] and x['rc'] in (0,1) for x in (b,h))
  assert b['items'].keys()==h['items'].keys() and len(b['items'])==d['cases']
  z['labels']={n:[x['items'][n][0] for x in (b,h)] for n in b['items']}
  assert all(y in ('pass','fail') for pair in z['labels'].values() for y in pair)
 tr=read(f/'witness-trace.json')
 z['matched_items']=sum(len(w.get('items',{})) if '__' not in k else sum(x.isdecimal() for x in w) for record in tr.values() for w in record.values())
 audit[k]=z
 rows.append([k,d['repo'],d['cases'],*[d.get(x,'') for x in ('correct_pass','variants','target_reject','base_pass','head_pass','f2p')],z['matched_items'],d['completed']])
 print(rows[-1],z['responses'])
with open('首批执行-12-21.csv','w') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow('任务 仓库 用例 正确版通过 变体数 目标显式拒绝 Base通过 Head通过 F2P 见证匹配 完成时间'.split());w.writerows(rows)
P('首批核对-12-21.json').write_text(json.dumps(audit,ensure_ascii=False,indent=1)+'\n')
