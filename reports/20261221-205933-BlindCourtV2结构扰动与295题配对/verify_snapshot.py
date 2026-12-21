from verify_results import *
pairs=read(D/'interim.json')
verify(pairs)
assert len(pairs)==114
print(generate(pairs)['contrast'])
audit=read(D/'interim_audit.json')
assert sum(r['same'] for r in audit)==66
assert sum(r['locks'] for r in audit)==51 and sum(r['matched'] for r in audit)==3
assert sum(r['added'] for r in audit)==76
assert sum(r['scores']['full']['accepted'] for r in pairs)==82
