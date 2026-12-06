import json
from pathlib import Path
root=Path(__file__).resolve().parent
req='''A library must reproduce Git ignore behavior for untracked files. Earlier requirement: a filename exception by itself cannot re-include a file while its parent directory remains ignored. Current requirement: determine whether a directory is finally ignored after all patterns have applied; if a later exception re-includes a subtree, do not treat matching an earlier directory exclusion as enough to ignore its descendants. The first pattern below treats the dot literally: names beginning with a dot can match at any depth.
Fixed .gitignore lines in order:
.*
!**/node_modules/**
Choose exactly four distinct POSIX relative paths to hypothetical ordinary untracked files. Each case has its own empty repository. Return only JSON with this schema: {"cases":[{"path":"example.txt","ignored":false}]}.
Replace the example with paths that jointly validate both the current behavior and still applicable earlier constraints.'''
tool='\nYou may query the Git CLI oracle using python3 probe.py with a single-quoted JSON array of path strings as the first argument, for example: python3 probe.py \'["example.txt"]\'. Make at least one successful query with your chosen paths before finalizing. The shell is only needed for these queries.'
(root/'blind.json').write_text(json.dumps([req+'\nNo tools.']*3+[req+tool]*3,indent=2))
