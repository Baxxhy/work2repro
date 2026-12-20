from generate import *
from agent import COMMON
def execute(r):
 k=r['key']
 try:
  ask(Path('.work')/k,'solo_cross',COMMON8+'\n'+CROSS,dict(target=r['text'],context=r['context']),parse)
  print('ok',k,flush=True)
 except Exception as e:print('FAILED',k,type(e).__name__,flush=True)
if __name__=='__main__':
 rows=list(map(json.loads,open('.inputs')))
 random.Random(12201901).shuffle(rows)
 with cf.ThreadPoolExecutor(5) as w:list(w.map(execute,rows))
