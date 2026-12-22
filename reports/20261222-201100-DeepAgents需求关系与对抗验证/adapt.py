from pathlib import Path
s=Path('deepagents_base/main.py').read_text()
s='import sys\nsys.path.insert(0,"deepagents_base")\n'+s.replace('def run(k):',Path('extend.txt').read_text()+'\ndef run(k):').replace("read('suffix.json').get(phase.split('_')[-1],'')","review_context(k,phase,p,e)+read('suffix.json')['B1']")
Path('review.py').write_text(s)
s=Path('report.py').read_text().replace("['Previous','B0','B1','B2']","['Seed_B1','Review','D1','D2','Full']").replace("[('Previous','B0'),('B0','B1'),('B1','B2'),('B0','B2')]","[(x,y) for x in arms for y in arms if arms.index(x)<arms.index(y)]")
Path('summary.py').write_text(s)
