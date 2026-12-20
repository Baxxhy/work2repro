from evaluate import *
def sha(data):
 return hashlib.sha256((json.dumps(data,ensure_ascii=False,indent=1)+'\n').encode()).hexdigest()
def main():
 db=read('TE_suites.json');truth=read('TE历史-12-20.json')
 for k,r in db.items():
  r.pop('sets')
  t=truth[k]
  r['group']='Dirty' if not all(s[1]=='p' for s in t) else 'Flip' if 'fp' in t else 'CleanNo'
 for line in P('首批冻结-12-20.txt').read_text().splitlines():
  digest,f=line.split()
  assert digest==(sha(db) if f=='.te' else hashlib.sha256(P(f).read_bytes()).hexdigest()),f
 print('TE frozen inputs and prompt',collections.Counter(v['group'] for v in db.values()))
 for line in P('分批冻结-12-20.txt').read_text().splitlines():
  digest,g=line.split()
  d=read('SG_'+g+'.json')
  for r in d.values():r.pop('sets')
  assert sha(d)==digest,g
  print(g,len(d),'frozen inputs verified')
if __name__=='__main__':main()
