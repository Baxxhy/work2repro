import json
from pathlib import Path
def isolated():
 k='0666-000'
 full={v:pool[k]['free'] for g,v,pool in map(json.loads,open('TE执行-12-20.jsonl')) if k==g}
 one={v:pool[k]['free'] for g,v,pool in map(json.loads,open('TE单任务复验-12-20.jsonl')) if k==g}
 assert one==full=={'base':['pass','assert','pass'],'head':['pass']*3}
 print('TE isolated free replay agrees on 6/6 calls')
if __name__=='__main__':isolated()
