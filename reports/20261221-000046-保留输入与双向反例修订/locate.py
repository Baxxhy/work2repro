from prepare import *
import collections
from score import save
def extract():
 root=P('../../benchmarks/testexplora-local')
 out={}
 for t in load(root/'lite517/merged.json'):
  k=t['task']
  if k not in db:continue
  h=(root/t['logs']/'head.log').read_text(errors='ignore')
  out[k]=re.findall(r'(?m)^.*?_tex_test\.py:(\d+): in (test_\w+)\s*$',h)
 dump('历史栈-12-21.json',out)
def main():
 rows=[];h=load('历史核对-12-21.json')['TE'];traces=load('历史栈-12-21.json')
 ds=load('TE-calls.json');extra=load('Extra-calls.json')
 for k,records in h.items():
  r=db[k];fns={n.name:n for n in ast.walk(ast.parse(r['code'])) if isinstance(n,ast.FunctionDef)}
  xs=collections.defaultdict(list)
  for l,fn in traces[k]:xs[fn].append(int(l))
  al=ds[k]['alignment']['checks'];al2=extra[k]['hidden_alignment']['checks']
  for i,(direction,kind) in enumerate(records,1):
   if direction[-1]!='f':continue
   fn=r['ids'][i-1].split('[')[0].split('::')[-1]
   line=xs[fn].pop(0) if xs[fn] else 0
   if line:assert fns[fn].lineno<=line<=fns[fn].end_lineno
   rows.append(dict(task=k,idx=i,kind=kind,fn=fn,line=line,statement=r['code'].splitlines()[line-1].strip()[:155] if line else '',ast=int(line in atoms(r['code'])),proposed=int(any(c['line']==line for c in al)),valid=int(any(c['line']==line and 'error' not in c for c in al)),main=int(any(c['line']==line and c.get('witnesses') for c in al)),hidden=int(any(c['line']==line and c.get('witnesses') for c in al2))))
  if any(xs.values()):print('unused',k,xs)
 save('历史失败行',rows)
 for a in ('line','ast','proposed','valid','main','hidden'):print(a,sum(bool(r[a]) for r in rows))
 for r in rows:
  if r['valid'] or not r['line']:print(r)
if __name__=='__main__':
 if '--extract' in sys.argv:extract()
 main()
