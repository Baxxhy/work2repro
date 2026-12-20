import freeze,json
with open('SG_pytest.json','w') as f:
 json.dump({k:{a+('' if m=='diag' else '_'+m):freeze.module(s,m) for a,s in pool.items() for m in (['diag','same','matrix'] if a.endswith('cross') else ['diag'])} for k,pool in json.load(open('SG_probes.json')).items()},f)
