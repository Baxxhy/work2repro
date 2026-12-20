from maskinfo import *
for i,p in masks().items():
 print(i)
 print([a[:155] for a in p.splitlines() if a.startswith('+') and a[1:].strip()][:30])
