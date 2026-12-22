import csv,math,pathlib
src=pathlib.Path('../20261222-182624-DeepAgents基础能力强化与失败机理分析/interim.csv')
data={(r['task'],r['arm']):r for r in csv.DictReader(src.open(encoding='utf-8-sig'))}
rows=[]
for b in ['SG','TE']:
 pairs=[(r,data[k,'B2']) for (k,a),r in data.items() if a=='B1' and r['bench']==b and (k,'B2') in data]
 for x,y in pairs:
  for r in (x,y):r['usable']=str(int(r['valid'])*int(r['final_exit0']))
 for h in 'valid final_ran final_exit0 usable reran requests tokens seconds'.split():
  s,t=zip(*[(float(x[h]),float(y[h])) for x,y in pairs])
  wins=[x['task'] for x,y in pairs if float(x[h])<float(y[h])]
  loss=[x['task'] for x,y in pairs if float(x[h])>float(y[h])]
  n=len(wins)+len(loss)
  p=min(1,2*sum(math.comb(n,i) for i in range(min(len(wins),len(loss))+1))/2**n)
  rows.append([b,h,len(pairs),round(sum(s),2),round(sum(t),2),len(wins),len(loss),len(s)-n,p if h not in ('requests','tokens','seconds') else '',','.join(wins),','.join(loss)])
  print(rows[-1][:9], [x[-9:] for x in wins+loss] if h=='usable' else '')
with open('pairs.csv','w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow('bench metric n B1_total B2_total higher lower same exact_p higher_tasks lower_tasks'.split());w.writerows(rows)
