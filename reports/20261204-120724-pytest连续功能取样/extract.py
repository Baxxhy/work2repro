import re
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text().splitlines()
release = section = ""
rows = []
for i, line in enumerate(lines[:-1]):
    if re.fullmatch(r"=+", lines[i+1]) and line.startswith("pytest "):
        release, section = line, ""
    if re.fullmatch(r"-+", lines[i+1]):
        section = line
    match = re.match(r"^- `#(\d+) <[^>]+>`_: (.*)", line)
    if section.lower() in {"features", "new features"} and match:
        rows.append((release, match[1], match[2], i+1))
        if len(rows) == 20:
            break
assert len(rows) == 20
for version, issue, brief, line in rows:
    print(version.split()[1], issue, line, brief)
