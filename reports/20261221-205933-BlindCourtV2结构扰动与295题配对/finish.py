from verify_results import *
from datetime import datetime
from zoneinfo import ZoneInfo
pairs=read(D/'配对评分-12-21.json')
verify(pairs)
results=generate(pairs)
tim=datetime.now(ZoneInfo('Asia/Shanghai'))
suffix=tim.strftime('%m-%d')
status='完整' if len(pairs)==295 else '部分'
lines=['# 295 题队列'+status+'结果','',f'北京时间 2026-12-21 20:59:33 开始，{tim:%Y-%m-%d %H:%M:%S} 汇总。完成 {len(pairs)}/295（{len(pairs)/295:.1%}）。只统计完整配对。','',
'|数据集与对照|任务|仓库|V2 严格达标|对照严格达标|独赢/平/独输|精确 p|仓库分组 p|','|---|---:|---:|---:|---:|---:|---:|---:|']
for k,x in results['contrast'].items():
    lines.append(f"|{k}|{x['n']}|{x['repos']}|{x['full']} ({x['full']/x['n']:.1%})|{x['other']} ({x['other']/x['n']:.1%})|{x['wins']}/{x['tie']}/{x['loss']}|{x['p']:.4g}|{x['cluster_p']:.4g}|")
lines+=['','SG 主指标为 Sound，TE 为 Clean Flip。消融仅在对应 30 题子集上配对。双侧 McNemar 精确检验和仓库整体翻转的符号置换检验均未校正多重比较。','',
'|组别|任务|初稿→最终|新增/丢失|矩阵|明确诊断|实际扰动|合入任务|F2P 同名保留|平均调用|均耗时秒|空交付|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for k,x in results['overall'].items():
    lines.append(f"|{k}|{x['n']}|{x['draft_strict']}→{x['strict']}|{x['gain']}/{x['lost']}|{x['matrix']}|{x['diagnostic']}|{x['injected']}|{x['with_edits']}|{str(x['retained'])+'/'+str(x['initial']) if x['initial'] else '—'}|{x['calls']:.2f}|{x['seconds']/x['n']:.1f}|{x['empty']}|")
lines+=['','## 逐题差异','']
for r in pairs:
    v=r['scores']['full']
    if v['code']['strict']!=v['draft']['strict']:
        lines.append(f"- {r['id']}，{r['repo']}，初稿到最终 {int(v['draft']['strict'])} → {int(v['code']['strict'])}，合入 {v['accepted']} 次，兜底 {v['fallback']}。")
lines+=['','[逐题结果](逐题结果-12-21.csv) · [配对评分](配对评分-12-21.json) · [项目分布与复算](复算统计-12-21.json) · [方法和限制](快照诊断-12-21.md)。未配对任务见下。','']
lines+=sorted(set(read(D/'cohort.json')['SG']+read(D/'cohort.json')['TE'])-{r['id'] for r in pairs})
name='配对与消融结果-'+suffix+'.md'
(D/name).write_text('\n'.join(lines).rstrip()+'\n')
if name not in (D/'README.md').read_text():
    with (D/'README.md').open('a') as f:f.write('\n[队列汇总]('+name+')\n')
