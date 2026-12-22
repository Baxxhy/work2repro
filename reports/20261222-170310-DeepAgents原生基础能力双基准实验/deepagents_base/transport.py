from pathlib import Path
import json
m=json.loads(Path('.private/catalog').read_text())
for item in m['models']:
    item.update(shell_type='disabled',apply_patch_tool_type=None,experimental_supported_tools=[],supports_search_tool=False)
    item.pop('tool_mode',None)
Path('.private/model.json').write_text(json.dumps(m))
