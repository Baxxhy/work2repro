import csv,glob,collections
old=list(csv.DictReader(open(glob.glob('../20261220-014*/逐规格配对-12-20.csv')[0],encoding='utf-8-sig')))
rows={r['instance']+'_'+r['spec']:r for r in csv.DictReader(open('直出全量-12-20.csv'))}
assert len(old)==len(set(r['规格'] for r in old))==100
w=csv.writer(open('同规格两轮直出-12-20.csv','w'),lineterminator='\n')
w.writerow(['key','lite','full','lite_hint','lite_hit','full_hit'])
stats=collections.Counter()
for r in old:
 s=rows[r['规格']]
 y=next((k for k in ['sound','fp','miss'] if s[k]=='1'),'only_control')
 w.writerow([r['规格'],r['直出'],y,r['首要线索'],r['直出覆盖'],s['hit']])
 stats[r['直出'],y]+=1
print(stats)
print(collections.Counter(i['规格'].split('.')[0] for i in old if (i['直出']=='S')!=(rows[i['规格']]['sound']=='1')))
print(collections.Counter((i['首要线索'],rows[i['规格']]['sound']) for i in old if i['直出']=='-'))
