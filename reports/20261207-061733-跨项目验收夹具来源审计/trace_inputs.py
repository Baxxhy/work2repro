"""Trace static fixture references backward from archived assertion call sites."""
import argparse
import ast
from collections import Counter
import csv
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parent
START=re.compile(r'''^\s*cat\s+>\s*(?:"([^"]+)"|'([^']+)'|([^\s<]+))\s*<<-?\s*['"]?(\w+)['"]?\s*;?\s*$''')
START_ANY=re.compile(r'''<<-?\s*['"]?(\w+)['"]?\s*(?:;.*)?$''')
DEF=re.compile(r'^\s*(?:local\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$')
VAR=re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)')
SHELL_META=re.compile(r'[\s"\x27;|&()<>=,]')
WINDOW=160


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def normalize(text):
    return VAR.sub(lambda m:'$'+(m[1] or m[2]),text)


def references(text,path):
    return path in SHELL_META.split(normalize(text))


@dataclass(frozen=True)
class Fixture:
    path: str
    begin: int
    end: int
    sha256: str


@dataclass
class Script:
    lines: list
    fixtures: list
    skipped: set
    defines: dict


@lru_cache(maxsize=None)
def load(path):
    lines=path.read_text().splitlines()
    fixtures, skipped, defines=[],set(),{}
    i=0
    while i<len(lines):
        line=lines[i]
        exact=START.match(line)
        generic=START_ANY.search(line) if '<<' in line else None
        if exact or generic:
            marker=exact[4] if exact else generic[1]
            end=next((j for j in range(i+1,len(lines)) if lines[j].strip()==marker),None)
            if end is not None:
                if exact:
                    name=normalize(next(g for g in exact.groups()[:3] if g is not None))
                    fixtures.append(Fixture(name,i+1,end+1,sha('\n'.join(lines[i+1:end])+'\n')))
                skipped.update(range(i,end+1))
                i=end+1
                continue
        m=DEF.match(line)
        if m:
            defines.setdefault(m[1],[]).append(i)
        i+=1
    return Script(lines,fixtures,skipped,defines)


def trace(script,ass,n_steps=5):
    lowest=max(ass-WINDOW,0)
    visited=set()
    seen={}

    def visit(index,depth):
        if index in visited or index<lowest or index in script.skipped or depth<0:
            return
        visited.add(index)
        line=script.lines[index]
        for f in script.fixtures:
            if f.end<=index and references(line,f.path):
                previous=seen.get(f.path)
                if previous is None or (index,f.end)<(previous['reference'], -previous['write_end']):
                    last=max((x for x in script.fixtures if x.path==f.path and x.end<=index),key=lambda s:s.end)
                    seen[last.path]=dict(path=last.path,write_line=last.begin,
                                         write_end=last.end,reference=index+1,sha256=last.sha256)
        m=DEF.match(line)
        rhs=m[2] if m else line
        for v in VAR.finditer(rhs):
            name=v[1] or v[2]
            previous=next((p for p in reversed(script.defines.get(name,[])) if lowest<=p<index),None)
            if previous is not None:
                visit(previous,depth-1)
        if '$?' in rhs:
            previous=next((p for p in range(index-1,lowest-1,-1) if p not in script.skipped and
                           script.lines[p].strip() and not script.lines[p].lstrip().startswith('#')),None)
            if previous is not None:
                visit(previous,depth-1)
    visit(ass-1,n_steps)
    return seen


def evidence(path,positions):
    script=load(path)
    links={}
    for ass in positions:
        if not script.lines[ass-1].lstrip().startswith('skip '):
            found=trace(script,ass)
            for filename,entry in found.items():
                links.setdefault(filename,{})[entry['sha256']]=entry
    return links


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive_root',type=Path)
    p.add_argument('previous_index',type=Path)
    p.add_argument('registry',type=Path)
    a=p.parse_args()
    with a.registry.open(newline='') as f:
        status={(r['trial'],int(r['round'])):r['status'] for r in csv.DictReader(f)}
    with a.previous_index.open(newline='') as f:
        tickets=list(csv.DictReader(f))
    rows, details=[],[]
    for t in tickets:
        prev=ast.literal_eval(t['prior_lines'])
        after=ast.literal_eval(t['current_lines'])
        a_paths,b_paths=[evidence(a.archive_root/t[filename], ps) for filename,ps in [('prior_file',prev),('current_file',after)]]
        common=a_paths.keys() & b_paths.keys()
        changed=sorted(n for n in common if a_paths[n].keys().isdisjoint(b_paths[n].keys()))
        shared=sorted(n for n in common if a_paths[n].keys()==b_paths[n].keys())
        if changed:
            label='matched_path_changed'
        elif common:
            label='matched_without_definite_change'
        elif a_paths or b_paths:
            label='no_common_path'
        else:
            label='no_literal_input_path'
        row={k:t[k] for k in ('task','trial','round','origin','requirement','scenario','static_status')}
        row.update(status=status[t['trial'],int(t['round'])],fixture_status=label,
                   prior_paths=len(a_paths),later_paths=len(b_paths),same_paths='; '.join(shared),
                   changed_paths='; '.join(changed))
        rows.append(row)
        if changed:
            details.append(dict(**row,prior_file=t['prior_file'],current_file=t['current_file'],
                                before={n:a_paths[n] for n in changed},after={n:b_paths[n] for n in changed}))
    assert len(rows)==353
    with (ROOT/'断言与静态夹具-12-07.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)
    (ROOT/'确定路径内容变化-12-07.json').write_text(json.dumps(details,ensure_ascii=False,indent=2)+'\n')
    print('all',dict(Counter(x['fixture_status'] for x in rows)))
    print('pending',dict(Counter(x['fixture_status'] for x in rows if x['status']=='待原生复跑')))
    for d in details:
        print(d['task'],d['round'],d['scenario'],d['changed_paths'])


if __name__=='__main__':
    main()
