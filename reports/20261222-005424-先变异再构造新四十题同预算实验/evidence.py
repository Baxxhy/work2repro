"""Collect short observations and setup errors from replay logs. Not used in grading."""
import json,re
from pathlib import Path
from plan import read,save

def text(v):
    s=re.sub(r'/tmp/[A-Za-z0-9_.-]{6,}/','/tmp/<run>/',str(v))
    return s[:180]

def main():
    pairs={}
    metadata={}
    for k in Path('sample.txt').read_text().split():
        sg='__' in k
        versions=('gold',k.rsplit('_',1)[-1]) if sg else ('head','base')
        rows=read(Path('.scores',k+'.json'))
        entry={}
        for a,record in rows.items():
            pair={}
            for version in versions:
                r=record[version]
                pair[version]=dict(errors=[text(x) for x in r.get('errors',[])],setup=text(r.get('error','')),
                                      values={i:text(x['preview']) for i,x in r.get('trace',{}).items() if 'preview' in x})
            entry[a]=pair
        pairs[k]=entry
        metadata[k]=list(rows['z3'])
    save('观测与错误摘录-12-22.json',pairs)
    print('SG task versions',sum(len(v) for k,v in metadata.items() if '__' in k))
    print('TE task versions',sum(len(v) for k,v in metadata.items() if '__' not in k))

if __name__=='__main__':main()
