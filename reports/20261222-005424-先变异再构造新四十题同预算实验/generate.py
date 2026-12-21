"""Standalone single-requirement entry, no benchmark or scoring required."""
import argparse
from pathlib import Path
from plan import prepare,save
from construct import schedule
from build import generate

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('requirement',type=Path)
    p.add_argument('--entry',action='append',default=[])
    p.add_argument('--signature',action='append',default=[])
    p.add_argument('--sg',action='store_true')
    p.add_argument('--name',required=True)
    a=p.parse_args()
    if not a.name or a.name in ('.','..') or Path(a.name).name!=a.name:p.error('Invalid name')
    folder=Path('.runs',a.name)
    t=dict(benchmark='SG' if a.sg else 'TE',text=a.requirement.read_text(),entries=a.entry,signatures=a.signature)
    for tag in ('direct','mutation','driver'):prepare(a.name,t,tag)
    for fn,*args in schedule(a.name,t):fn(*args)
    sources,record=generate(folder,a.sg)
    save(folder/'record.json',record)
    for arm,code in sources.items():(folder/(arm+'.py')).write_text(code)
    print(folder,record['syntax'])
