"""Export only public task inputs. Use the two organizations' original data files."""
import os,json,sys
from pathlib import Path

def tasks(base, sg):
    all_te=json.loads((base/'data.json').read_text())
    lite={r["task"] for r in json.loads((base/'lite517/merged.json').read_text())}
    te={f'{n:04}-{i:03}':keys for n,i,_,keys in json.loads((base/'tasks.json').read_text())}
    result={}
    for k in Path('sample.txt').read_text().split():
        if k in sg:
            d=sg[k]
            keys=[e.removeprefix('/root/my_repo/').removeprefix('/testbed/') for e in d['entries']]
            result[k]=dict(benchmark='SG',repo=k.split('.')[0],entries=keys,text=d['text'])
        else:
            assert k in lite
            row=all_te[int(k.split('-')[0])]
            docs=json.loads(row['documentation'])
            body='\n\n'.join(t+'\n'+docs[t] for t in te[k] if t in docs)
            assert body,k
            result[k]=dict(benchmark='TE',repo=row['repo'],entries=te[k],text=body)
    return result

if __name__=='__main__':
    public=tasks(Path(os.environ['B']),json.loads(Path('.cache/sg.json').read_text()))
    Path('.cache/public.json').write_text(json.dumps(public,ensure_ascii=False))
    for k,v in public.items():print(k,v['entries'][:1],len(v['text']))
