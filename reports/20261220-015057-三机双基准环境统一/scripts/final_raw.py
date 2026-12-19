"""Read all selected before/after logs on one host and bind them to the current manifest."""
import json,sys,csv,gzip,hashlib
from pathlib import Path
host,run=sys.argv[1:]
home=Path.home()/'Baxxhy/BugReproduce/bench_preflight'
mp=home/'bench_manifest.json'
doc=json.loads(mp.read_text())
assert doc['host']==host
sha=lambda b:hashlib.sha256(b).hexdigest()
for n,h in doc['files'].items():assert sha((home.parent/n).read_bytes())==h,n
pairs={}
for r in csv.DictReader(open('cases-'+host+'.csv')):
 ds,i=r['ds'],r['id']
 key=ds+'_'+i
 assert key not in pairs
 d=Path(r['src'])
 entry=doc['cases'][ds][i]
 assert r['image']==entry['image'] and r['tag']==entry['tag'],key
 assert sha(r['base'].encode())==entry['hashes']['base_commit']
 if key=='tdd_sphinx-doc__sphinx-7985':
  d=home/'live7985/runs'/run
  result=json.loads((d/'result.json').read_text())
  assert result['manifest_sha256']==sha(mp.read_bytes()) and result['status']=='target_transition'
  assert result['image']==entry['image'] and result['hashes']==entry['hashes']
  assert result['after']['exit']==0
  expected=[result[t]['sha256'] for t in ('before','after')]
 else:
  assert r['after']=='0'
  expected=[r['hash_'+t] for t in ('before','after')]
 actual=[sha(gzip.open(d/(key+'.'+t+'.gz'),'rb').read()) for t in ('before','after')]
 assert actual==expected,key
 pairs[key]=[entry['image'],entry['hashes'],actual]
assert len(pairs)==725
print(json.dumps(dict(manifest_sha256=sha(mp.read_bytes()),pairs=len(pairs),logs=len(pairs)*2,pair_digest=sha(json.dumps(pairs,sort_keys=True).encode()))))
