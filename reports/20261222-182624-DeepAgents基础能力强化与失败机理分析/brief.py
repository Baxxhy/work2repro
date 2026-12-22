from report import *
for a in sys.argv[1:]:
 for i,x in enumerate(read(Path('.evidence',a+'.json'))):
  r=x['stats']
  if r['strict']:continue
  err=next((e for e in x['events'] if e['tag'] in ('gold','head')),None)
  tag='CLEAN' if r['clean'] else 'FAIL'
  print(i,r['task'][-7:],tag,r['hit'],r['entry'],(err['summary'][-130:] if err else (';'.join(v[1] for v in x['assertions']) or x['source'][-130:] or 'EMPTY')[:130]).replace('\n',' '))
