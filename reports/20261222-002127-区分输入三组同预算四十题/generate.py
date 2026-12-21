"""Generate three matched input sets for one API. No benchmark files or scoring needed."""
from argparse import ArgumentParser
from pathlib import Path
from build import outputs
from model import save
import plan,transport

def generate(t,folder):
    plan.ask=transport.first_object
    for role in ['space','driver','direct','mutation']:
        plan.stage(folder.name,t,role)
    tests,info=outputs(folder,t['benchmark']=='SG')
    save(folder/'choices.json',info)
    for arm,code in tests.items():
        (folder/f'test_{arm}.py').write_text(code)
    return info

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('requirement',type=Path)
    p.add_argument('--entry',action='append',default=[])
    p.add_argument('--signature',action='append',default=[])
    p.add_argument('--sg',action='store_true')
    p.add_argument('--name',required=True,help='New local run name, one path component')
    args=p.parse_args()
    if not args.name or args.name in ('.','..') or Path(args.name).name!=args.name:p.error('Invalid directory name')
    task=dict(benchmark='SG' if args.sg else 'TE',text=args.requirement.read_text(),entries=args.entry,signatures=args.signature)
    folder=Path('.runs')/args.name
    info=generate(task,folder)
    print(folder,info['picks'],info['solver']['status'])
    if info.get('syntax'):raise SystemExit(info['syntax'])
