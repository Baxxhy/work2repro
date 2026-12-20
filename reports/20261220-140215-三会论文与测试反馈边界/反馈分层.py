import glob,csv,collections
p=glob.glob('../20261220-020255-*/直出全量-12-20.csv')[0]
r=list(csv.DictReader(open(p)))
assert len(r)==len(set((x['instance'],x['spec']) for x in r))==291
def project(x):return x['instance'].split('.')[0]
allp=sorted(set(map(project,r)))
out=csv.writer(open('反馈分项目-12-20.csv','w'),lineterminator='\n')
out.writerow(['项目','总数','正确版不通过','正确版通过','通过且达标','通过但漏检','通过但仅控制未过','正确版通过且变异行全覆盖','其中达标','其中漏检','其中仅控制未过'])
def counts(g):
 a=[sum(int(x[k]) for x in g) for k in ('sound','miss')]
 b=len(g)-sum(a)
 assert b==sum(x['control']=='1' and x['sound']==x['miss']=='0' for x in g)
 return [len(g),*a,b]
for name in ['合计',*allp]:
 group=[x for x in r if name=='合计' or project(x)==name]
 good=[x for x in group if x['gold_kind']=='passed']
 assert all((x['gold_kind']=='passed')==(x['fp']=='0') for x in group)
 out.writerow([name,len(group),len(group)-len(good),*counts(good),*counts([x for x in good if x['hit']=='1.0'])])
print('项目数',len(allp),'规格数',len(r))
passed=[x for x in r if x['gold_kind']=='passed']
print('正确版通过',len(passed),'含漏检的项目数',len(set(project(x) for x in passed if x['miss']=='1')))
print('正确版通过且触发目标',collections.Counter((x['mutant_kind'],x['sound'],x['control']) for x in passed if x['mutant_kind']!='passed'))
print('正确版不通过且目标不通过',sum(x['gold_kind']!='passed' and x['mutant_kind']!='passed' for x in r))
