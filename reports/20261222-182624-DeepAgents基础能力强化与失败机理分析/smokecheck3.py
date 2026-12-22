from regression import *
for p in [*Path('.runs/fixture3').iterdir(),*Path('.runs/smoke3_B2').iterdir()]:
 print(p,inspect(p))
 d=read(p/'done.json');print(d)
 for x in sorted(p.glob('exec/*/event.json'),key=lambda x:int(x.parent.name)):
  e=read(x)
  if 'pytest' in e['cmd'][:88] or 'check.py' in e['cmd'][:88]:
   print(e['before']==d['sha'],e['code'],(e['stdout']+e['stderr'])[-94:])
