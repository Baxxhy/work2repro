from replay import *
def run_head(k):
 dest=out/(k+'.draft.json')
 if dest.exists():return
 f=L/'.work'/k
 code=read(f/'draft.json')['code']
 script=(L/'te_eval.py').read_text()
 assert script.count("('base','head')")==1
 script="__file__="+repr(str(L/'te_eval.py'))+"\n"+script.replace("('base','head')","('head',)")
 p=sp.run([str(L/'.venv/bin/python'),'-B','-c',script,'--score'],input=json.dumps({k:{'final':dict(code=code)}}),text=True,capture_output=True,timeout=1300)
 if p.returncode:
  print('error',k,p.stderr[-150:]);return
 task,side,o=json.loads(p.stdout)
 assert task==k and side=='head'
 save(dest,{'base':{'final':read(f/'base0.json')},'head':o[k]})
 print('ok',k,flush=True)
if __name__=='__main__':
 def eligible(row):
  if row['ds']!='TE' or not row.get('changed'):return False
  a=read(L/'.work'/row['id']/'base0.json')
  return a['rc'] in (0,1) and not a['collection'] and not any(v[0]=='error' for v in a['items'].values()) and any(v[0]=='fail' for v in a['items'].values())
 ids=[x['id'] for x in sorted(read(P('.cache.json')),key=lambda x:-x.get('strict',0)) if eligible(x)]
 with cf.ThreadPoolExecutor(7) as pool:list(pool.map(run_head,ids))
 print('finished')
