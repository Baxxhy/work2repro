from model import *
a=Luna(Path('.ping/new'))
print(a.query([dict(role='user',content='Output a bash block containing echo OK for Mini-SWE-Agent.')]))
