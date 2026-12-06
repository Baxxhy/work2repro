from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
root=Path(__file__).resolve().parent
repo='DeepCommit-ai/SWE-Milestone-data'
revision='3500478e740d42583277c2658aa7729eb36e10f4'
meta=requests.get(f'https://huggingface.co/api/datasets/{repo}/revision/{revision}',timeout=20)
meta.raise_for_status()
names=[x['rfilename'] for x in meta.json()['siblings'] if x['rfilename'].endswith(('milestones.csv','dependencies.csv','SRS.md','classification.json','non-graded_milestone_ids.txt'))]
def fetch(name):
    path=root/'upstream'/name
    if path.exists():
        return
    response=requests.get(f'https://huggingface.co/datasets/{repo}/resolve/{revision}/{name}',timeout=30)
    response.raise_for_status()
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(response.content)
with ThreadPoolExecutor(12) as pool:
    list(pool.map(fetch,names))
print(len(names))
