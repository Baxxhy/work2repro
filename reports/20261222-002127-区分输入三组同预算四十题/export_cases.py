"""Export abstract input descriptions, selector proposals and activation without target sources."""
import json
from pathlib import Path
from model import save
from plan import read

def main():
    record=read('输入方案-12-22.json')
    out={}
    for k,v in record.items():
        d=Path('.runs',k)
        s=read(d/'space/result.json')
        out[k]=dict(axes=s['axes'],observe=s['read'],
                    proposals={a:read(d/a/'result.json')['selection']['inputs'] for a in ['direct','mutation']},
                    mutations=read(d/'mutation/result.json')['plan'].get('mutants',[]))
    save('特征与错误假设-12-22.json',out)
if __name__=='__main__':main()
