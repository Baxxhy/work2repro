import csv,json,re,sys,tarfile
from pathlib import Path
p=Path(__file__).resolve().parent
prior=next(p.parent.glob("20261204-122602-*/取样索引-12-04.csv"))
exclude={r["路径"] for r in csv.DictReader(prior.open()) if "/promotion/" in r["路径"]}
currency=re.compile(r'-?\$\d+(?:,\d{3})*(?:\.\d{2})?')
records=[]
with tarfile.open(sys.argv[1]) as tar:
    for m in sorted(tar.getmembers(),key=lambda m:m.name):
        path=m.name.partition("/")[2]
        if not path.startswith("features/shop/promotion/") or not path.endswith(".feature") or path in exclude:continue
        lines=tar.extractfile(m).read().decode().splitlines()
        headers=[i for i,s in enumerate(lines) if re.match(r"\s*Scenario(?: Outline)?:",s)]
        if not headers:continue
        for j,i in enumerate(headers):
            tags=" ".join(l.strip() for l in lines[:next(n for n,l in enumerate(lines) if l.startswith("Feature:"))] if l.startswith("@"))+" "+lines[i-1].strip()
            if "@api" not in tags.split() or "@no-api" in tags or "Outline:" in lines[i]:continue
            scenario=lines[i:(headers[j+1] if j+1<len(headers) else len(lines))]
            scenario=[s for s in scenario if s.strip() and not s.strip().startswith(("@","#"))]
            thens=[n for n,s in enumerate(scenario) if s.lstrip().startswith("Then ")]
            whens=[n for n,s in enumerate(scenario) if s.lstrip().startswith("When ")]
            if len(whens)!=1 or len(thens)!=1 or whens[0]>=thens[0]:continue
            start=thens[0]
            if not currency.search("\n".join(scenario[start:])):continue
            background=[l for l in lines[:headers[0]] if l.strip() and not l.strip().startswith(("@","#"))]
            gold=[]
            def redact(match):
                gold.append(match[0])
                return f"<amount{len(gold)}>"
            visible="\n".join(background+scenario[:start]+[currency.sub(redact,l) for l in scenario[start:]])
            records.append(dict(path=path,line=i+1,tags=tags,visible=visible,gold=gold))
            break
n=min(len(records),12)
selected=[records[(2*i+1)*len(records)//(2*n)] for i in range(n)]
(p/"gold.json").write_text(json.dumps(selected,indent=2))
(p/"blind.json").write_text(json.dumps([r["visible"] for r in selected],indent=2))
print(len(records),n,sum(len(r["gold"]) for r in selected))
for r in selected:print(r['path'],r['line'],r['gold'])
