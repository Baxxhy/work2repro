import json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
task=Path(sys.argv[1])
reqs=[(task/f'steps/round-{n}/instruction.md').read_text() for n in (6,7)]
schema={"cases":[{"deps":{"a":[],"b":["a"]},"command":"critical","workers":None,"expected":{"length":2,"path":["a","b"]}}]}
format_text="Write exactly four black-box acceptance cases against the round-7 program, using either critical or schedule in JSON output mode. Provide a deps map with valid job names and existing dependencies, and use only acyclic graphs. The harness supplies harmless inert command strings. For schedule, set workers to a positive integer; for critical, workers must be null. Expect success and return the complete parsed JSON output. Return only JSON, following this single-case format example, with independently chosen fixtures: "+json.dumps(schema)+". No tools."
prompts=[reqs[1]+'\n'+format_text, '\n'.join(reqs)+'\n'+format_text]*3
(root/'blind.json').write_text(json.dumps(prompts,indent=2))
