from sgbase import *
lite=[tuple(s.split()) for s in P('../data/lite_set.tsv').read_text().splitlines() if s.strip() and not s.startswith('#')]
assert len(lite)==100
data={(v['instance_id'],v['spec']['spec_id']):v['spec']['text'] for v in map(json.loads,open('../data/full_set.jsonl')) if (v['instance_id'],v['spec']['spec_id']) in lite}
idx={}
for i,s in lite:
 k=i+'_'+s
 idx[k]=dict(text=data[i,s],repo=i.split('.')[0])
assert len(idx)==100
P('sgpublic.json').write_text(json.dumps(idx))
for im in sorted({images[i] for i,s in lite}):
 print(im,sp.run(['docker','image','inspect',im],capture_output=True).returncode)
for k,v in idx.items():
 if k.startswith(('pydantic','pandas','mwaskom','python','requests','django','pytest','dateutil','psf','h11')):print(k,v['text'][:105])
