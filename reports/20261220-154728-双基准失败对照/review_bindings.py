# Review labels from reading generated target expressions and patch locations.
from pathlib import Path
import csv,collections
D=Path(__file__).parent
rows=list(csv.DictReader((D/'SG任务-12-20.csv').open()))
notes={
15:'宇宙学名称字段的赋值与表格列的构造属于不同对象',
47:'关键词计数与下标访问都可能抛 KeyError，后者未经过计数入口',
50:'变异位于 fitsheader 脚本，测试构造 WCS',
51:'应观察 fitsheader 的 close，实际构造 WCS',
69:'超时配置校验与聚合配置校验对象不同',
108:'映射为 Plot.on，测试调用 Plot.scale',
221:'同名 publish 绑定到 RootConfig 而非 ProjectConfig',
224:'环境选择行为被测成元数据文件定位',
246:'默认模板初始化被测成 RootConfig 初始化',
264:'回归预测误差图被测成偏依赖展示对象',
273:'回归预测误差图被测成分类边界展示对象',
274:'回归预测误差图被测成校准展示对象',
278:'make 模式入口被测成工具模块的属性访问',
280:'构建命令解析器被测成快速初始化解析器'}
for n in range(55,63):notes[n]='客户端变异，测试直接调用 SqlAlchemyStore 的同名方法'
out=[]
for i,note in notes.items():
 r=rows[i]
 assert r['group']=='漏检' and r['hit']=='0.0' and r['idx']==str(i)
 out.append(dict(id=r['id'],mapping=r['mapping'],bound=r['target'],observation=note))
with (D/'SG入口复核-12-20.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
print('selected mismatches',len(out),collections.Counter(a['id'].split('.')[0] for a in out))
