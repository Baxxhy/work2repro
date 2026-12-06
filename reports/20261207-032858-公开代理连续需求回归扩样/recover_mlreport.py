"""Reconstruct mlreport from selected complete file writes in the original agent trajectory."""
import argparse
import hashlib
import json
from pathlib import Path
import re

WRITES = (
    {7:"types.go", 9:"go.mod", 10:"evaluate.go", 12:"compare.go", 31:"report.go", 36:"main.go"},
    {39:"evaluate.go", 44:"main.go", 51:"report.go", 57:"types.go", 60:"compare.go"},
)


def recover(path, steps):
    trajectory=json.loads(path.read_bytes())
    files={}
    for step,expected in steps.items():
        for call in trajectory["steps"][step]["tool_calls"]:
            text=call.get("arguments",{}).get("keystrokes","")
            header,_,body=text.partition("\n")
            match=re.fullmatch(r"cat > (?:/app/)?([a-z.]+) << '([A-Z]+)'",header)
            if match and match[1]==expected:
                code,_,trailer=body.rpartition("\n"+match[2])
                assert code and not trailer.strip(), (step,expected)
                files[expected]=code+"\n"
                break
        else:
            raise ValueError((step,expected))
    return files


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("round1",type=Path)
    cli.add_argument("round2",type=Path)
    cli.add_argument("out",type=Path)
    args=cli.parse_args()
    files={}
    for number,(log,steps) in enumerate(zip((args.round1,args.round2),WRITES,strict=True),1):
        files.update(recover(log,steps))
        build=args.out/f"round{number}"
        build.mkdir(parents=True,exist_ok=True)
        for name,body in sorted(files.items()):
            (build/name).write_text(body)
            print(number,name,hashlib.sha256(body.encode()).hexdigest())


if __name__=="__main__":
    main()
