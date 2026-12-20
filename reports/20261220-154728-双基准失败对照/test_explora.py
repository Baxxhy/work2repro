import json,collections,re,hashlib,sys,csv
from pathlib import Path as P
from collections import Counter,defaultdict
D=P(__file__).parent
N='-12-20.csv'
def save(fn,rows):
 with (D/(fn+N)).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
x=json.load(open('lite517/merged.json'))
def caseinfo(r):
 s=r.get('score')
 if not s:return {}
 return {k:s['base'][k][0]+v[0] for k,v in s['head'].items()}
def folder(r):
 d=P(r['path']).parent
 return d if r.get('replay') else P(r['logs'])
def log(r,b):
 f=folder(r)/(b+'.log')
 return f.read_text(errors='replace') if f.is_file() else ''
def parse(z):
 z=re.sub(r'\x1b\[[;\d]*m','',z)
 z=z.split(' FAILURES ',1)[-1]
 z=re.split(r'^=+ (?:warnings summary|short test summary info)',z,flags=re.M)[0]
 v=re.split(r'^_+ (.+?) _+ *$',z,flags=re.M)
 return [(k,t) for k,t in zip(v[1::2],v[2::2])]
def groups(r):
 o=caseinfo(r);s=r.get('score',{});c=Counter(o.values())
 hc=r.get('head_counts',{});e=hc.get('error',0)+hc.get('errors',0)
 h=bool(c['ff']+c['pf']+e); f=bool(c['fp'])
 def lines(k):return set(map(tuple,s.get(k,[])))
 i=lines('entry');d=lines('change');hit=lines('hits')
 return dict(id=r['task'],repo=r['repo'],pr=r['pr'],source=r['source'],group='无配对' if not o else ('有翻转' if f else '无翻转')+('且Head有失败或错误' if h else '且Head干净'),n=len(o),pp=c['pp'],ff=c['ff'],fp=c['fp'],pf=c['pf'],errors=e,entry=len(i),ec=len(i&hit),changed=len(d),cfg=len(d&hit))

from concurrent.futures import ThreadPoolExecutor
def signature(txt):
 es=re.findall(r'^E +(.+)',txt,re.M)
 e=es[0].strip() if es else '?'
 if "module 'inspect' has no attribute 'getargspec'" in e:return '旧inspect接口'
 if 'DID NOT RAISE' in e:return '未抛预期异常'
 if e.startswith(('assert ','AssertionError','Failed:','Failed ')):return '断言及显式失败'
 if e.startswith('SystemExit'):return '进程退出'
 if e.startswith(('ModuleNotFoundError','ImportError')):return '模块与导入'
 if e.startswith('AttributeError'):return '属性访问'
 if e.startswith('TypeError'):return '类型与调用'
 if e.startswith(('FileNotFoundError','NotADirectoryError','PermissionError')):return '文件与路径'
 if 'CredentialsError' in e or 'gaierror' in e:return '凭据或网络'
 if e.startswith(('ValueError','KeyError','IndexError','LookupError')):return '值或索引'
 return '其他'
def causes(r,arm):
 names=[k for k,v in caseinfo(r).items() if v[arm]=='f']
 if not names:return {}
 q=parse(log(r,['base','head'][arm]))
 assert len(q)==len(names),r['task']
 out={}
 for k,(title,b) in zip(names,q):
  assert k==('::'+title) or k.endswith('::'+title) or k.partition('::')[0].strip('.').endswith(title.split('.')[0]) and k.partition('::')[2]==title.partition('.')[2],(k,title)
  out[k]=signature(b)
 return out
def detail(r):
 g=groups(r);a=causes(r,0);b=causes(r,1)
 arr=[dict(id=g['id'],index=i,direction=v,base=a.get(k,''),head=b.get(k,'')) for i,(k,v) in enumerate(caseinfo(r).items(),1)]
 return g,arr
if __name__=='__main__':
 with ThreadPoolExecutor(10) as pool:both=list(pool.map(detail,x))
 g=[t[0] for t in both];arr=[a for _,l in both for a in l]
 save('TE任务',g);save('TE用例',arr)
 for k in ['ff','fp','pf','pp']:
  print(k,sum(a['direction']==k for a in arr))
 for side,dr in [('head',['ff','pf']),('base',['fp'])]:
  t=[a for a in arr if a['direction'] in dr]
  print(side,Counter(a[side] for a in t))
  print('tasks',Counter(v for k,v in set((a['id'],a[side]) for a in t)))
 print('same ff',sum(a['base']==a['head'] and a['direction']=='ff' for a in arr))
 print('head errors',sum(a['errors'] for a in g),'allfail',sum(a['n']>0 and a['n']==a['ff']+a['pf'] for a in g))
 print('cfg',Counter(('change' if a['cfg'] else 'nohit' if a['changed'] else 'na',bool(a['fp'])) for a in g if a['n']))
 print('flip',Counter((bool(t['fp']),bool(t['ff']+t['pf']+t['errors'])) for t in g if t['n']))
 print('repo',Counter(a['repo'] for a in g if a['ff']+a['pf']+a['errors']).most_common(7))

