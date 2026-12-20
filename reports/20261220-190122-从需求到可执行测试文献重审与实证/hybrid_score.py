from verify import load_any,write,outcome
s=load_any('SG交换消融-12-20.jsonl');all_states=load_any('SG触发-12-20.jsonl')
assert len(s)==1
rows=[]
for k,r in s.items():
 assert set(r)==set(all_states[k])
 for v,x in sorted(r.items()):
  assert set(x)=={'symbol','activation','switch_setup','switch_oracle'}
  for a,d in x.items():
   if a in ('symbol','activation'):assert d==all_states[k][v][a]
   diag=''.join(d['matrix'][i][i] for i in range(4))
   rows.append(dict(task=k,version=v,policy=a,setup='activation' if a in ('activation','switch_setup') else 'symbol',oracle='symbol' if a in ('symbol','switch_setup') else 'activation',outcome=outcome(d,'diag'),diag=diag))
write('单例交叉消融',rows)
print('case crossover',len(rows),'statuses')
for r in rows:
 if r['outcome']!='pass':print(*r.values())
