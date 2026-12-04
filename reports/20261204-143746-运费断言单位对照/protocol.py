import json
from pathlib import Path
base=next(Path('..').glob('20261204-142855*/blind.json'))
content=json.loads(base.read_text())[1].split('Feature:',1)[1].split('\nReturn JSON',1)[0]
carts=[(1,0),(0,1),(1,1),(1,2)]
prompts=[]
manifest=[]
for repeat in range(3):
    for order,unit in [('ascending','cents'),('descending','dollars'),('ascending','dollars'),('descending','cents')]:
        cart_order=carts if order=='ascending' else list(reversed(carts))
        data=', '.join(f'({a},{b})' for a,b in cart_order)
        statement=f'Write the expected shipping fees for these four fixed carts in this order. Each pair is quantities (Cheap Jacket, Expensive Jacket): {data}.'
        prompts.append(f'Feature:{content}\n{statement} Return JSON only: {{"cases":[{{"fee":number}}, ...]}}. The fee must be expressed in US {unit}. No tools.')
        manifest.append(dict(index=len(prompts),repeat=repeat+1,order=order,unit=unit,carts=cart_order))
Path('blind.json').write_text(json.dumps(prompts,indent=2))
Path('design.json').write_text(json.dumps(manifest,indent=2))
