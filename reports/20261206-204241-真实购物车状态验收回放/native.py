"""Exercise the upstream login view and durable cart state in SQLite."""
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
    ROOT_URLCONF=__name__,ALLOWED_HOSTS=['testserver'],
    SESSION_ENGINE='django.contrib.sessions.backends.db',
    MIDDLEWARE=['django.contrib.sessions.middleware.SessionMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware'],
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    SITE_ID=1,USE_TZ=True,STATIC_URL='/static/',SECRET_KEY='temporary-test-only',DEFAULT_AUTO_FIELD='django.db.models.AutoField',
    TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True}])
django.setup()
from django.core.management import call_command
from oscar.test import factories
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import path
from oscar.apps.basket.models import Basket
from oscarapi.views.login import LoginView

urlpatterns=[path('api/login/',LoginView.as_view())]
call_command('migrate',interactive=False,verbosity=0,skip_checks=True)
products={k:factories.create_product(title=k,price=Decimal(10),num_in_stock=50) for k in ('owned','saved','guest')}
names={v.pk:k for k,v in products.items()}
def add(owner,status,quantity,product):
    b=factories.create_basket(empty=True)
    b.owner=owner
    b.status=status
    b.save()
    b.add_product(products[product],quantity=quantity)
    return b
def contents(basket):
    return {names[line.product_id]:line.quantity for line in basket.lines.all()}
def expected(c):
    return {'active':(dict(owned=2) if c['open'] else {}) | (dict(guest=3) if c['guest'] else {}),
            'saved_status':'Saved' if c['saved'] else None,'saved':{'saved':4} if c['saved'] else {}}
def execute(c,i):
    user=get_user_model().objects.create_user(username=f'customer{i}',password='fixture-only-password')
    client=Client()
    if c['open']:
        add(user,'Open',2,'owned')
    saved=add(user,'Saved',4,'saved') if c['saved'] else None
    if c['guest']:
        anon=add(None,'Open',3,'guest')
        session=client.session
        session[settings.OSCAR_BASKET_COOKIE_OPEN]=anon.pk
        session.save()
    response=client.post('/api/login/',data={'username':user.username,'password':'fixture-only-password'},content_type='application/json')
    assert response.status_code==200,response.content
    current=Basket.objects.get(pk=client.session[settings.OSCAR_BASKET_COOKIE_OPEN])
    if saved:
        saved.refresh_from_db()
    return {'active':contents(current),'saved_status':saved.status if saved else None,'saved':contents(saved) if saved else {}}
import itertools
root=Path(__file__).resolve().parent
if len(sys.argv)>1:
    suites={i:json.loads((root/f'pred-{i:02}.json').read_text())['cases'] for i in range(1,7)}
else:
    suites={0:[dict(zip(('open','saved','guest'),flags)) for flags in itertools.product((False,True),repeat=3)]}
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['suite','case','open','saved','guest','expected','oracle','actual','model_pass','oracle_pass'])
for i,cases in suites.items():
    for j,c in enumerate(cases,1):
        assert all(type(c[k]) is bool for k in ('open','saved','guest'))
        a=execute(c,10*i+j)
        e=expected(c)
        pred=c.get('expected',e)
        writer.writerow([i,j,c['open'],c['saved'],c['guest'],json.dumps(pred,sort_keys=True),json.dumps(e,sort_keys=True),json.dumps(a,sort_keys=True),pred==a,e==a])
