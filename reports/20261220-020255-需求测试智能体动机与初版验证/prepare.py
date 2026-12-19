from pathlib import Path
import shutil,json
here=Path(__file__).resolve().parent
base=here.parent/'native-full291-retry59-1214'
deb=here.parent/'behavior-lite100-1214-011321-run'
selected={('test_pipeline','S5'),('test_pipeline','S19'),('test_deprecated_fields','S17'),('test_deprecated_fields','S22')}
lines=[l for l in (base/'supplement291/subset.tsv').read_text().splitlines() if l.startswith('pydantic__') and (l.split('.')[2],l.split()[-1]) in selected]
assert len(lines)==4
for arm in ('formal','review','direct'):
    d=here.parent/(here.name+'-'+arm)
    d.mkdir()
    (d/'audit').mkdir()
    (d/'four.tsv').write_text('\n'.join(lines)+'\n')
    for f in ['hide_runtime.py','mask_view.py','native_adapter.py','run_hidden.py']:
        shutil.copy2(base/f,d/f)
    for f in ['isolated.py','plan.py']:
        shutil.copy2(here/f,d/f)
    f=d/'native_adapter.py'
    old='            with native_client(container,prompt_text,self.model,tmp):'
    new='            from plan import augment\n            prompt_text=augment(CLI,self.model,prompt_text,targets[0].spec,stem,'+repr(arm)+')\n'+old
    assert f.read_text().count(old)==1
    f.write_text(f.read_text().replace(old,new))
    f=d/'run_hidden.py'
    src=f.read_text().replace('/root/lby-docker/testexplora-engine','/root/lby-docker').replace('/root/Baxxhy/work2/benchmarks/SpecGuardBench/native-full291-20261214-130824/full_set.tsv',str(d/'four.tsv')).replace('"--n-concurrent","4"','"--n-concurrent","2"').replace('hidden-full291','pilot-'+arm)
    assert str(d/'four.tsv') in src
    f.write_text(src)
    launcher=(base/'launch.sh').read_text().split('folder=')[0].replace('output-$1','output')
    (d/'launch.sh').write_text(launcher+'exec .venv/bin/python "$r/run_hidden.py" "$@"\n')
    for f in d.glob('*.py'):compile(f.read_text(),str(f),'exec')
    print(arm,lines)
