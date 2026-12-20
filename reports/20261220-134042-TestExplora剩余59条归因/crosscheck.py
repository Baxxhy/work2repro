"""Supplementary evidence checks, run from the local experiment root."""
from pathlib import Path as P
import json,re
from labels import labels
data=json.load(open('data.json'))
for k in labels:
    d=P('out')/k
    prompt=(d/'prompt.txt').read_text()
    raw=(d/'test_generated.py').read_text()
    patch=data[int(k[:4])]['code_patch']
    if k[:4] in ('0390','0393','1187','1193','1196','1198','1199','1200'):
        line='from patroni.global_config import GlobalConfig'
        assert line in raw and line in prompt.split('### Output Format ###')[-1]
    for key,line in [('0342-000','from sh import StreamReader'),('0662-000','from examples.fourFn import test'),('0899-000','from test_fuzzywuzzy import assertLess'),('0319-000','from waitress.tests.test_task import TestThreadedTaskDispatcher')]:
        if k==key:assert line in raw and line in prompt.split('### Output Format ###')[-1]
    if k=='0783-000':assert 'namespaceidx=' in raw and 'namespaceidx=' in prompt
    if k.startswith(('0456','0457')):
        for i in (1,2):
            line=f'from taskiq.scheduler.scheduled_task.v{i} import ScheduledTask'
            assert line in prompt and line in raw
    terms={'0038-000':'-import StringIO','0900-000':'-trans_table=string.maketrans','0782-000':'+MAX_FILETIME_EPOCH_DATETIME','0840-000':'+class NoAvailablePushIDError','0841-000':'+class HeadersReceived','1117-001':'+def choose_encoder','1173-000':'+class WalBlobLengthError','1173-001':'+class LsnMismatchError'}
    if k in terms:assert terms[k] in patch
    if k.startswith('1425'):assert not json.loads(data[1425]['documentation'])
    if k in ('0939-000','0943-000'):
        assert 'empty dictionary' in prompt.lower() and 'unrecognized' in raw
    if k in ('1201-000','1340-000'):
        assert re.search(r'parametrize\(\s*["\x27]request["\x27]',raw)
print('提示词、生成代码与补丁关键事实核对通过')
