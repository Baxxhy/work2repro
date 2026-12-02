"""Independent reference and no-op checks. Run outside model-visible directories."""
import argparse
import json
import os
from pathlib import Path
import shutil
from pilot import BASE, CELLS, prepare, dump, score

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("name", choices=CELLS)
    parser.add_argument("--candidate", type=int)
    args=parser.parse_args()
    root=args.root.resolve()
    line=CELLS[args.name][0]
    check_root=root/("control" if args.candidate is None else f"candidate-check{args.candidate}")
    cell=prepare(check_root,args.name)
    repo=cell/"ws/repo"
    if args.candidate is None:
        if CELLS[args.name][1]:
            raise ValueError("Upstream reference assumes the original fixture.")
        release = BASE/"kits/sylius/1.1/exec/release"
        records=[json.loads(f.read_text()) for f in (release/"gold").glob("*.json")]
        iid=json.loads((cell/"setup.json").read_text())["instance_id"]
        ref=next(j for j in records if j.get("item_id")==iid)
        for rel in ref["files"]:
            dest=repo/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(release/"gold_tree"/rel,dest)
        wiring={"services":ref["di_fragment"]}
        (repo/"behat_services.yml").write_text(json.dumps(wiring))
    else:
        source=root/args.name
        for rel in json.loads((source/"generated.json").read_text()):
            dest=repo/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/"ws/repo"/rel,dest)
    report={"original":score(cell,"correct")}
    if report["original"]["pass"]:
        target=repo/"src/Sylius/Bundle/ApiBundle/Applicator/ArchivingShippingMethodApplicator.php"
        src=target.read_text()
        effect=(r"$data->setArchivedAt(\DateTime::createFromImmutable($this->clock->now()));"
                if line==13 else "$data->setArchivedAt(null);")
        assert src.count(effect)==1
        target.write_text(src.replace(effect,"/* operation leaves the archive state unchanged */"))
        report["noop"]=score(cell,"noop")
    dump(cell/"control.json",report)
    print(report)
