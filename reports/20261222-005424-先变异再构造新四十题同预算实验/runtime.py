"""Read dependency mounts from the benchmark setup, never prior solutions or their grades."""
from pathlib import Path
import json,os
from model import save

def mounts(k):
    b=Path(os.environ['B'])
    base=Path('/root/lby-docker')
    result=[]
    for folder in ['lite517/second','lite517/repaired','lite517/extra','fix4/import-resampled','fix4/out','fix3/out','fix2/out','repair/out']:
        f=b/folder/k/'mounts.json'
        if f.exists():
            result.extend(map(Path,json.loads(f.read_text())))
    result.extend([base/'testexplora-local-deps'/k,base/'tex-repair/common',base/'tex-repair/boot'])
    return list(dict.fromkeys(str(d) for d in result if d.is_dir() and d.resolve().is_relative_to(base)))

if __name__=='__main__':
    save('mounts.json',{k:mounts(k) for k in Path('sample.txt').read_text().split() if '__' not in k})
