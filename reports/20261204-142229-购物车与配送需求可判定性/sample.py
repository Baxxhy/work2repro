import hashlib,json,re,sys,tarfile
from pathlib import Path
out = Path(__file__).resolve().parent
items=[]
with tarfile.open(sys.argv[1]) as tar:
    paths={m.name.split('/',1)[1]:m for m in tar.getmembers() if m.isfile() and '/' in m.name and m.name.endswith('.feature')}
    for domain in ('cart','shipping'):
        group=sorted((p for p in paths if p.startswith(f'features/shop/{domain}/')), key=lambda p: hashlib.sha256(p.encode()).hexdigest())
        print(domain,len(group))
        for p in group[:4]:
            lines=tar.extractfile(paths[p]).read().decode().splitlines()
            i=next(i for i,l in enumerate(lines) if l.strip().startswith('Feature:'))
            j=next(j for j,l in enumerate(lines[i+1:],i+1) if not l.strip() or l.strip().startswith(('Background:','Scenario:','@')))
            starts=[k for k,l in enumerate(lines) if re.match(r'^\s*Scenario(?: Outline)?:',l)]
            story='\n'.join(l.strip() for l in lines[i:j])
            scenario='\n'.join(lines[starts[0]:starts[1] if len(starts)>1 else len(lines)]).strip()
            print(p,story,scenario,sep='\n')
            items.append((p,story))
(out/'blind.json').write_text(json.dumps(['Using just this shop requirement, propose one concise black-box acceptance test. Return JSON {"cases":[{"given":"specific setup","when":"actions","then":"observable checks"}]}. Use realistic concrete data as needed. No tools.\n'+s for _,s in items],indent=2))
(out/'paths.json').write_text(json.dumps([p for p,_ in items],indent=2))
