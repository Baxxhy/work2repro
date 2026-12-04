"""Recreate the seven-row ledger from the comment shard and public GitHub patches."""
from pathlib import Path
import csv,email,hashlib,re,sys
import pandas as pd
from bs4 import BeautifulSoup
table=pd.read_parquet(sys.argv[1]); directory=Path(sys.argv[2])
cases=[
(2101148240,"5a2e4c4855","46f48ef693","并发缺陷修复","质疑非空断言无法区分旧实现；曾改强随后恢复简单断言。","固定样本"),
(2143258177,"5d4de81e22","905b8d11d8","测试迁移","从版本前缀改查实际版本；最终退回 4.0. 前缀，精确检查留作待办。","固定样本"),
(2159399891,"a69e6fbed2","a69e6fbed2","分析器规则修正","补无公开构造器的空类型，要求分析器产生诊断。","固定样本"),
(2159493522,"f53f13c687","fa47fbea74","用户可见诊断功能","从内部方法转向公开服务路径并核对错误包含具体类型。","固定样本"),
(2346370582,"dc3402e429","8df3f4049","配置加载新功能","原 SQL 创建实体并查回；改用配置和重载，再查询系统表。关联单测另行存在。","定向追加"),
(2331535039,"3883ee744","95f3ecfc6","新增 API 过滤条件","审查记录返回结构缺失；后续变更过滤参数并加 HTTP 状态断言，不能将修复归因于单行。","定向追加"),
(2325336094,"1edb43705b","1edb43705b","新增事件分派","匿名代理缺构造参数；改用具名测试代理工厂并补初始化。后续测试另有演化。","定向追加")]
fields=["样本","项目","PR","功能性质","审查概要","PR最终状态","评论","评论版本","首个核对提交","再核对提交","再核对提交署名","索引成员关系","PR补丁SHA256","版本化改动链接"]
with open("审查证据-12-04.csv","w",newline="") as out:
 w=csv.writer(out,lineterminator="\n");w.writerow(fields)
 for iid,first,last,kind,note,group in cases:
    r=table[table.comment_id==iid].iloc[0];n=r.pr_number
    page=BeautifulSoup((directory/f"{n}.html").read_bytes(),"html.parser")
    state=next(t.get_text(strip=True) for t in page.select('[class*="StateLabel"]') if t.get_text(strip=True) in ('Merged','Closed','Open'))
    patch=(directory/f"{n}.patch").read_bytes()
    commits={s[:40]:email.message_from_string(s.split('\n',1)[1]) for s in re.split(r'^From (?=[0-9a-f]{40} )',patch.decode(),flags=re.M)[1:]}
    get=lambda prefix:next(k for k in commits if k.startswith(prefix))
    assert r.comment_commit in commits and list(commits).index(get(first))>list(commits).index(r.comment_commit)
    root="https://github.com/"+r.repository
    w.writerow([group,r.repository,n,kind,note,state,f"{root}/pull/{n}#discussion_r{iid}",r.comment_commit,get(first),get(last),commits[get(last)]["From"].split("<")[0].strip(),r.comment_author_association,hashlib.sha256(patch).hexdigest(),root+"/commit/"+get(last)])
