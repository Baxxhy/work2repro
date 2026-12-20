from judge import *
b=P('../20261220-222347-双闭环需求测试原型与小样消融')
d=read(b/'.inputs')
out={}
for k in ['test_titles_S16','test_pipeline_S5','0394-000']:
 r=read(b/('SG_probes.json' if k.startswith('test') else 'TE_probes.json'))[k]['Dual']
 out[k]=dict(text=d[k]['text'],code=r['code'],ids=['test_scenario_'+i for i in r['cases']],repo=k.split('_')[0])
dump('.examples',out)
