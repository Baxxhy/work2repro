"""Single-reader primary concern. Recreate identifiers; keep comment text upstream."""
import json,csv,sys,collections
import pandas as pd
from pathlib import Path
rows=json.loads(Path(sys.argv[1]).read_text())
groups={
"路径或触发条件偏离": [4,22,24,34,52,55],
"结果或判据": [1,2,7,10,14,17,18,26,28,29,33,36,40,42,43,44,49,56,58],
"需增加或分清场景":[3,15,37,41,45,47,50,57,62,63],
"运行条件或测试准备":[9,19,20,25,27,31],
"维护或组织方式":[5,6,8,11,12,16,21,23,30,32,35,38,39,46,48,51,54,59,60],
"其他或信息不足":[13,53,61]}
assert sorted(i for g in groups.values() for i in g)==list(range(1,64))
flags=pd.read_parquet(sys.argv[2],columns=['comment_id','bot_like_reviewer']).set_index('comment_id')
with open("项目评论逐条初筛-12-04.csv","w",newline="") as out:
 w=csv.writer(out,lineterminator="\n");w.writerow(["序号","项目","PR","评论编号","主要意见","账号机器人外观标记","原始评论"])
 for i,r in enumerate(rows,1):
    repo=r["repository"];n=r["pr_number"];id=r["comment_id"]
    w.writerow([i,repo,n,id,next(k for k,v in groups.items() if i in v),flags.loc[id,"bot_like_reviewer"],f"https://github.com/{repo}/pull/{n}#discussion_r{id}"])
print({k:len(v) for k,v in groups.items()})
