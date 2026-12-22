"""Resume an interrupted discovery run using only the matching generation directory."""
import json
import shutil
import time
from channel import save


def with_checkpoint(generate, source, timeout=1800, finish=False):
    def resume(session,*args):
        # Never use assertion outcomes, semantic evaluations or the other reference.
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if (source/"error.txt").exists():
                break
            if not finish and (source/"draft.json").exists() and not (source/"entry.json").exists():
                break
            if (source/"final.py").is_file() and (finish or (source/"entry.json").is_file()):
                code=(source/"final.py").read_text()
                if not code.strip():
                    time.sleep(1)
                    continue
                for folder in source.glob("[0-9]*-*"):
                    shutil.copytree(folder,session.dest/folder.name)
                for pattern in ("*.json","exec*.py"):
                    for f in source.glob(pattern):
                        shutil.copy2(f,session.dest/f.name)
                session.cost=json.loads((session.dest/"cost.json").read_text())
                session.calls=len(list(session.dest.glob("[0-9]*-*")))
                session.tools=max([int(p.stem[4:]) for p in session.dest.glob("exec*.py")]+[0])
                save(session.dest/("resume.json" if finish else "restart.json"),dict(reused=True,calls=session.calls))
                return code
            time.sleep(5)
        save(session.dest/("resume.json" if finish else "restart.json"),dict(reused=False,calls=0))
        return generate(session,*args)
    return resume
