import csv,glob,collections,pathlib
def rows(path):
 return list(csv.DictReader(open(path,encoding='utf-8-sig')))
old=rows(glob.glob('../20261220-020255-*/同规格两轮直出-12-20.csv')[0])
assert len({r['key'] for r in old})==len(old)==100
print('100 对中两轮正确版均过')
keep=[r for r in old if r['lite']!='F' and r['full']!='fp']
print(len(keep),collections.Counter((x['lite'],x['full']) for x in keep))
delta=[x for x in keep if (x['lite']=='S')!=(x['full']=='sound')]
print('不一致',len(delta),collections.Counter(r['key'].split('.')[0] for r in delta))
print([(x['key'],x['lite'],x['full']) for x in delta][:3])
file=pathlib.Path('配对口径-12-20.csv')
if not file.exists():
 rec=rows(glob.glob('../20261220-140514-*/逐PR-12-20.csv')[0])
 cols='repo pr expected paired cases passed flips errors skipped detected strict strict_task'.split()
 with file.open('w') as f:
  w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore',lineterminator='\n')
  w.writeheader()
  for r in rec:
   if r['scope']=='fixed':w.writerow(r)
a=rows(file)
assert len(a)==len(set((r['repo'],r['pr']) for r in a))==330
for x in a:
 for k in x.keys()-{'repo','pr'}:x[k]=int(x[k])
 assert x['detected']==int(x['flips']>0)
 assert x['strict']==int(x['paired']==x['expected'] and x['detected'] and x['cases']==x['passed'] and not x['errors'])
print('仓库',len(set(x['repo'] for x in a)),'原汇总',[(k,sum(x[k] for x in a)) for k in ('paired','expected','detected','strict_task','strict')])
print('三档分布',collections.Counter((r['detected'],r['strict_task'],r['strict']) for r in a))
for label,g in [('正确版全过且无error且完整',[r for r in a if r['expected']==r['paired'] and r['cases']>0 and r['cases']==r['passed'] and not r['errors']]),('检出但未过严格口径',[r for r in a if r['detected'] and not r['strict']])]:
 print(label,len(g),'有翻转',sum(x['detected'] for x in g),'仓库',len({x['repo'] for x in g}),collections.Counter(r['repo'] for r in g).most_common(4))
 print('有失败用例',sum(x['passed']<x['cases'] for x in g),'含error',sum(x['errors']>0 for x in g),'配对不齐',sum(x['expected']!=x['paired'] for x in g))
 print('样例',[(x['repo'],x['pr'],x['cases'],x['passed'],x['flips']) for x in g[:4]])
