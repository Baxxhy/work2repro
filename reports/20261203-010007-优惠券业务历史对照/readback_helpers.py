from pathlib import Path
import shutil,json,yaml
from pilot import BASE
def add_reference(cell,name):
    refdir=BASE/'kits/sylius/1.1/exec/release'
    ref=json.loads((refdir/'gold'/('41a802d82da3adc9.json' if name.startswith('delete') else '789a5d06e650cd1c.json')).read_text())
    repo=cell/'ws/repo'
    for rel in ref['files']:
        p=repo/rel
        assert not p.exists(),rel
        p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(refdir/'gold_tree'/rel,p)
    p=repo/'behat_services.yml'
    d=yaml.safe_load(p.read_text()) if p.exists() else {'services':{}}
    assert not set(d['services']).intersection(ref['di_fragment'])
    d['services'].update(ref['di_fragment'])
    p.write_text(yaml.safe_dump(d))
