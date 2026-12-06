import csv,json
from pathlib import Path
root=Path(__file__).resolve().parent
def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))
with (root/'工件清单-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['repo','catalog','specifications','classification_files','base_edges','additional_edges'])
    for repo in sorted((root/'upstream').iterdir()):
        w.writerow([repo.name,len(rows(repo/'milestones.csv')),len(list(repo.glob('srs/*/SRS.md'))),len(list(repo.rglob('*classification.json'))),len(rows(repo/'dependencies.csv')),len(rows(repo/'additional_dependencies.csv')) if (repo/'additional_dependencies.csv').exists() else 0])
for p in sorted(root.glob('upstream/Burnt*/test_results/*5f5*/*classification.json')):
    j=json.loads(p.read_text())
    print(p.parent.name,{k:len(v) for k,v in j['stable_classification'].items() if k in ('fail_to_pass','pass_to_pass','none_to_pass')})
