import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import dateutil

assert dateutil.__version__=="2.9.0.post0"
root=Path(__file__).resolve().parent
module=Path(dateutil.__file__).parent
original=(module/"rrule.py").read_text()
changes={
    "until":[("equal","if until and res > until:","if until and res >= until:",2),
             ("one_day_late","if until and res > until:","if until and res > until + datetime.timedelta(days=1):",2)],
    "between":[("left","if i >= after:","if i > after:",1),("right","if i > before:","if i >= before:",1)],
    "exdate":[("also_rdate","iter(self._exdate)","iter(x for x in self._exdate if x not in self._rdate)",1),
              ("rule_only","iter(self._exdate)","iter(x for x in self._exdate if x in self._rdate)",1)]}
control={
    "until":'''from datetime import datetime
from dateutil.rrule import DAILY,rrule
def test_end():
    assert list(rrule(DAILY,dtstart=datetime(2020,1,1),until=datetime(2020,1,2))) == [datetime(2020,1,1),datetime(2020,1,2)]
''',
    "between":'''from datetime import datetime
from dateutil.rrule import DAILY,rrule
def test_endpoints():
    days=[datetime(2020,1,i) for i in (1,2,3)]
    assert rrule(DAILY,dtstart=days[0],count=3).between(days[0],days[2],inc=True)==days
''',
    "exdate":'''from datetime import datetime
from dateutil.rrule import DAILY,rrule,rruleset
def test_exclusions():
    days=[datetime(2020,1,i) for i in (1,2,3)]
    r=rruleset()
    r.rrule(rrule(DAILY,dtstart=days[0],count=3))
    r.rdate(days[1])
    for day in days[:2]:r.exdate(day)
    assert list(r)==[days[2]]
'''}
kind=sys.argv[1]
records=[]
for feature,variants in changes.items():
    rejected={"until":("sample2","test_count_and_until_must_not_be_supplied_together"),"between":("sample1","test_between_returns_empty_when_interval_contains_no_occurrences")}
    if kind=="diagnostic" and feature not in rejected:continue
    samples={"control":control[feature]} if kind=="control" else {
        f"sample{i}":json.loads((root/f"{feature}-{i}.json").read_text())["source"] for i in (1,2)}
    for name,old,new,expected in [("reference","","",0),*variants]:
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            shutil.copytree(module,d/"dateutil",ignore=shutil.ignore_patterns("__pycache__"))
            if name!="reference":
                assert original.count(old)==expected,(feature,old,original.count(old))
                (d/"dateutil/rrule.py").write_text(original.replace(old,new))
            for sample,code in samples.items():
                if kind=="diagnostic" and sample!=rejected[feature][0]:continue
                flags=["-k","not "+rejected[feature][1]] if kind=="diagnostic" else []
                path=d/(sample+".py")
                path.write_text(code)
                env={**os.environ,"PYTHONPATH":tmp,"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTEST_ADDOPTS":""}
                try:
                    r=subprocess.run([sys.executable,"-m","pytest","-q",path.name,*flags],cwd=tmp,env=env,capture_output=True,text=True,timeout=40)
                    rc,out=r.returncode,r.stdout+r.stderr
                except subprocess.TimeoutExpired:
                    rc,out=124,"timeout"
                records.append(dict(feature=feature,mode=name,sample=sample,rc=rc,output=out.replace(tmp,"<tmp>")))
                if kind=="control":assert rc==(0 if name=="reference" else 1),(feature,name,out)
(root/(kind+".json")).write_text(json.dumps({"version":dateutil.__version__,"sha256_rrule":hashlib.sha256(original.encode()).hexdigest(),"runs":records},indent=2))
