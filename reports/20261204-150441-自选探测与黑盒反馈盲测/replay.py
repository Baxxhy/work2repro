"""Execute Oscar's real offer models in an in-memory SQLite shop."""
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path
import django
import oscar
from django.conf import settings
from oscar import defaults

settings.configure(**{k:getattr(defaults,k) for k in dir(defaults) if k.startswith('OSCAR_')},
    INSTALLED_APPS=oscar.INSTALLED_APPS, DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}},
    HAYSTACK_CONNECTIONS={'default':{'ENGINE':'haystack.backends.simple_backend.SimpleEngine'}},
    SITE_ID=1,USE_TZ=True,STATIC_URL='/static/',SECRET_KEY='temporary-test-only',DEFAULT_AUTO_FIELD='django.db.models.AutoField',
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True}])
django.setup()
from django.core.management import call_command
from oscar.test import factories
from oscar.apps.offer.models import CountCondition,CoverageCondition,ValueCondition

call_command('migrate',interactive=False,verbosity=0,skip_checks=True)
prices=(6,10,14,8)
products=[factories.create_product(title=k,price=Decimal(p),num_in_stock=50) for k,p in zip('ABCX',prices)]
limited=factories.RangeFactory(products=products[:3])
expanded=factories.RangeFactory(products=products)
offer=factories.ConditionalOfferFactory()
classes=(CountCondition,CoverageCondition,ValueCondition)
kinds=('Count','Coverage','Value')
def measure(rule, counts):
    if rule==0:
        return sum(counts)
    if rule==1:
        return sum(q>0 for q in counts)
    return sum(p*q for p,q in zip(prices,counts))

def basket(qty):
    b=factories.create_basket(empty=True)
    for p,q in zip(products,qty):
        if q:
            b.add_product(p,quantity=q)
    return b

def evaluate(rule,qs):
    t=(3,3,30)[rule]
    b=basket(qs)
    def run(r,ran,limit,cart):
        cond=classes[r](range=ran,type=kinds[r],value=Decimal(limit))
        return bool(cond.is_satisfied(offer,cart))
    native=run(rule,limited,t,b)
    wrong=run(1-rule,limited,t,b) if rule<2 else run(2,limited,t,basket([int(q>0) for q in qs]))
    scope=run(rule,expanded,t,b)
    strict=run(rule,limited,Decimal(t)+(Decimal('0.01') if rule==2 else 1),b)
    eligible=qs[:3]
    m=measure(rule,eligible)
    expected=(m>=t,(measure(1-rule,eligible) if rule<2 else measure(2,[int(q>0) for q in eligible]))>=t,measure(rule,qs)>=t,m>t)
    assert (native,wrong,scope,strict)==expected
    return expected

# Witness for each error before scoring any output.
for rule,qs in enumerate([(3,0,0,0),(3,0,0,0),(5,0,0,0)]):
    actual=evaluate(rule,qs)
    assert actual[0]!=actual[1]
for rule in range(3):
    actual=evaluate(rule, (1,1,0,4))
    assert actual[0]!=actual[2]
    qs=(1,1,1,0)
    actual=evaluate(rule,qs)
    assert actual[0]!=actual[3]

writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['suite','rule','case','quantities','expected','native','counting_error','range_error','strict_error','unique_suite'])
for i in range(1,19):
    r=(i-1)%3
    rows=json.loads((Path(__file__).parent/'review'/f'pred-{i:02}.json').read_text())['cases']
    qs=[tuple(row[k] for k in 'ABCX') for row in rows]
    assert len(rows)==4 and all(sum(q)>0 and all(type(v) is int and 0<=v<=5 for v in q) for q in qs)
    for idx,(row,q) in enumerate(zip(rows,qs),1):
        assert type(row['qualifies']) is bool
        writer.writerow([i,kinds[r],idx,q,row['qualifies'],*evaluate(r,q),len(set(qs))==4])
