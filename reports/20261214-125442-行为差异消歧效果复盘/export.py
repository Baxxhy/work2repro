from detail import *
import csv,hashlib
ab=read('ablation.json')['rows']
nt={int(i):t for i,t in [l.split('\t') for l in Path('逐条归因.tsv').read_text().splitlines()]}
def tier(k):
 g=group(dec[k])
 if g!='removed':return g
 return 'internal' if ab[k]['full']==ab[k]['neutral'] else 'evidence'
def row(i,k):
 d=dec[k];a=tests['a',k];b=tests['b',k];r=ab.get(k,{})
 pi=read(Path('decisions',k,'public_input.json'))
 assert spec[k]['spec']['text']==pi['text']
 assert d['applied']==(d['status']=='solved')
 assert diff(d)==bool(r)
 assert not (diff(d) or h[k]['sound']!=v[k]['sound']) or i in nt
 out=dict(id=i,key=k,project=k.split('.')[0],tier=tier(k),reason=d.get('reason',''),
     candidates=len(d.get('plan',{}).get('candidates',[])),applied=int(d['applied']),difference=int(diff(d)),
     related_input=int(any(x.startswith('related_') for x in pi['sources'])),
     sources=' '.join(x['source'] for x in d.get('grounded',[])),
     removed=len(d.get('removed',[])),unresolved=len(d.get('unresolved',[])),
     removal_sources=' '.join(x['source'] for a in d.get('removed',[]) for x in a['sources']),
     baseline=kind(h[k]),trial=kind(v[k]),note=nt.get(i,''))
 for p,t,o in [('a',a,h[k]),('b',b,v[k])]:
  assert t['proof']['gold'][0]==o['gk'] and t['proof']['mutant'][0]==o['mk']
  out.update({p+'_'+field:int(o[field]) for field in ['det','gold','sound','cross']})
  out.update({p+'_'+field:o[field] for field in ['gk','mk','hit']})
  out[p+'_target']=target(t['test'])
  out[p+'_sha256']=hashlib.sha256(t['test'].encode()).hexdigest()
  for state in ('gold','mutant'):
   out[p+'_'+state+'_cases'],out[p+'_'+state+'_first']=t['proof'][state][1:3]
 return out
rows=[row(i,k) for i,k in enumerate(keys)]
with open('配对核验.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
# Numeric formula excerpts only. Do not export implementation bodies, model transcripts or tests.
mini={}
for k in ab:
 d=dec[k];p=d['plan']
 mini[k]=dict(domain=p['domain'],common=p['common'],variables=[{f:v[f] for f in ('name','role','type')} for v in p['variables']],
   options=[v['constraint'] for v in p['candidates']],facts=[{k:v[k] for k in ('source','constraint')} for v in d['grounded']],
   removed_at=[r['input'] for r in d['removed']])
Path('公式摘录.json').write_text(json.dumps(mini,ensure_ascii=False,indent=2)+'\n')
