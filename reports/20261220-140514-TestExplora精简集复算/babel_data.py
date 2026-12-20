from engine4 import P,save,shutil,evaluate,json
root=P('lite517')
k='0021-000'
d=root/'second'/k
d.mkdir(exist_ok=True,parents=True)
for f in ['meta.json','test_generated.py']:shutil.copyfile(P('out')/k/f,d/f)
data=P('/root/lby-docker/tex-repair/lite517/babel/babel')
assert (data/'global.dat').is_file() and (data/'locale-data').is_dir()
save(d/'settings.json',dict(paths=[],options=['-v',str(data)+':/opt/cldr:ro']))
save(d/'mounts.json',[])
(d/'compile.sh').write_text('cp /opt/cldr/global.dat babel/ && cp -r /opt/cldr/locale-data/. babel/locale-data/')
score=evaluate(d)
assert score['head'].keys()==score['base'].keys()==json.load(open(P('out')/k/'score.json'))['head'].keys()
save(d/'score.json',score)
print(score['head'])
