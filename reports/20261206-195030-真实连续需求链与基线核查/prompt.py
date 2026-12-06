import json
from pathlib import Path
root=Path(__file__).resolve().parent
older='Stage 1: Glob patterns support nested alternatives with braces, such as {a,{b,c}}. Valid nested alternatives match the union of the branches; malformed brace syntax should still report an error for a command-line glob.'
new='Stage 2: In .gitignore, an unclosed character class such as [abc is interpreted literally. This fallback works within brace alternatives as well. Command-line override globs supplied with -g continue to reject unclosed classes.'
common='Write exactly four black-box acceptance examples for the latest release. Each starts inside a separate Git working directory. The only visible candidate files are a, b, c, other, and [abc. You may set one line in .gitignore or one -g command-line glob (use null for missing). The runner invokes rg --no-config --files. Specify exact exit code and unordered file list. Avoid changing the fixture. Return JSON only, in this format: {"cases":[{"ignore":null,"glob":null,"exit":0,"files":["a","b","c","other","[abc"]}]}. No tools.'
prompts=[new+'\n'+common,older+'\n'+new+'\n'+common]*2
(root/'blind.json').write_text(json.dumps(prompts,indent=2))
