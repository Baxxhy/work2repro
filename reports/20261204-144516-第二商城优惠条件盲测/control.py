"""Finite-domain control for the probability of touching a distinguishing basket."""
from itertools import product
from math import comb
import csv,sys
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['rule','mode','separating_baskets','valid_baskets','chance_uniform_four_touch'])
for kind in ('Count','Coverage','Value'):
    masks=[]
    for qs in product(range(6),repeat=4):
        if not any(qs):
            continue
        vals=(6,10,14,8)
        eligible=qs[:3]
        qty=sum(eligible)
        distinct=sum(q>0 for q in eligible)
        amount=sum(v*q for v,q in zip(vals,eligible))
        if kind=='Count':
            n,wrong,extended,t=qty,distinct,sum(qs),3
        elif kind=='Coverage':
            n,wrong,extended,t=distinct,qty,sum(q>0 for q in qs),3
        else:
            n,wrong,extended,t=amount,sum(v for v,q in zip(vals,eligible) if q),amount+qs[-1]*8,30
        masks.append([(n>=t)!=s for s in (wrong>=t,extended>=t,n>t)])
    for j,label in enumerate(('counting_error','range_error','strict_error')):
        hits=sum(row[j] for row in masks)
        p=1-comb(len(masks)-hits,4)/comb(len(masks),4)
        w.writerow([kind,label,hits,len(masks),round(p,6)])
