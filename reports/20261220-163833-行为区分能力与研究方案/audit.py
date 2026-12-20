"""Validate manually reviewed records against the two archived task tables."""
import csv,collections
from pathlib import Path
D=Path(__file__).resolve().parent
def load(f):
 with f.open(encoding='utf8') as h:return list(csv.DictReader(h))
def write(n,arr):
 with (D/(n+'-12-20.csv')).open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=arr[0]);w.writeheader();w.writerows(arr)
src=D.parent/'20261220-154728-双基准失败对照'
def table(n):
 f=src/(n+'-12-20.csv')
 return load(f if f.exists() else D/(n+'-12-20.csv'))
sg=table('SG任务');te=table('TE任务')
a={
'输入对照':{
76:'列名只用 a 或 b，未用含下划线的列名，替换下划线不会改变结果。',
82:'版本号均非空，空串回退未触发。先确认空串是否在规格范围。',
84:'调用 median 时只给等间距或常量数列，均值与中位数相同。',
111:'测试了 legend=False，未与非空 label 组合。',
115:'cross=False 下不等长度均只差一，未测相差二。',
161:'字符串转整数失败走 ValueError，未构造 TypeError 路径。',
244:'名称至多一个短横线，一次替换与全部替换相同。还需审查断言容许的名字形式。',
247:'未测被额外去转义的竖线。负例的预期需要核实规格是否排他。',
250:'相等对象对复用同一 origin，未使新增的哈希依赖发生变化。',
254:'目标列列表均无重复，长度等于去重后长度。先核实重复列是否合法。'},
'观测与断言':{
28:'序列化状态只验字典类型，未验证长名称是否保留。需核实字段契约。',
40:'已有省略参数的重复列场景，但检查只在要求重命名时生效。',
41:'已有 copy=False，检查只在应复制时执行。须核实不复制的语义。',
71:'警告只查全局关键词及数字存在，未把建议值与对应字段绑定。',
79:'返回值只验类型，未核实默认方向是否反映在返回对象中。',
83:'反序列化检查名称和方向，未观察 metadata。是否有非空见证另需确认。',
86:'检查保存的原始提示，不一定观测最终提交的模板。',
125:'检查返回新对象，未确认调用前的对象配置保持不变。',
184:'期望从被测方计算的 repr 标志读取，标志与显示一起出错时可能自洽。',
190:'只要求结果非空，没有检验配置对生成 schema 的作用。',
213:'只检查 BuildConfig 类型，未核实 hooks 是否保留，输入也要能承载 hooks。',
220:'只检查字典类型，未核实内部矩阵的键值。'},
'签名与接口':{
8:'类型注解被改动，普通调用仍可返回字符串。',
46:'参数改名仍按位置传参，异常也被吞掉。',
121:'仅修改可空类型注解，运行值可保持相同。',
178:'参数改名，位置传参且未传播异常。',
196:'参数类型变宽，现有调用看不到注解差异。',
198:'参数改名，位置传参且吞异常。',
210:'config 参数改名，仍按位置调用。',
240:'env 参数改名，仍按位置调用。'},
'契约或可观察性待核':{
49:'构造函数默认值改变，但测试绕过构造器手设 verbose。',
97:'锁获取策略改变，正常的实例一致性可以不变。',
112:'新增内部计数器不影响原有图层检查，需判断是否违反公开约定。',
227:'location 与路径需要不同，需确认合法对象能否构造差异。',
238:'属性对象重新生成，同一返回对象内重复访问无法验证跨次缓存契约。',
245:'变异过滤转发参数，需确认其他参数在公开接口中是否允许。',
258:'可选参数默认值改变，原测试显式传参数且仅对真值检查转发。',
262:'属性改由 getter 提供，公开读取结果可相同。'},
'证据不足':{
20:'需确认是否到达 NotImplemented 分支及实际的等价判断。',
88:'测试含缺失变量检查，需进一步追踪传入 eval_fn 的参数与异常来源。',
272:'异常可能使 completed 为假而跳过断言，缺少逐步轨迹。'}}
labels={i:(g,z) for g,d in a.items() for i,z in d.items()}
sm=[r for r in sg if r['group']=='漏检' and r['hit'] and float(r['hit'])==1]
assert set(labels)=={int(r['idx']) for r in sm} and len(sm)==41
review=[]
for r in sm:
 g,z=labels[int(r['idx'])]
 review.append(dict(id=r['id'],repo=r['repo'],idx=r['idx'],group=g,evidence=z))
write('SG全覆盖漏检复核',review)
issues={
'0052-001':'isort 新增缓存与条件次序变化。需要核对公开需求是否约束重复调用和文件变更。',
'0119-002':'PyLaTeX 的 dumps 能力和 LatexObject 类型在已有场景重合。可试有同名方法但不属于该类的对象。',
'0253-000':'emoji 首字符是零宽连接符，上次临时回放 Base 抛错，Head 通过。',
'0394-001':'lingua-py 的概率归一化改变，现有排序与范围检查未区分。精确数值需另有依据。',
'0395-001':'requests-cache 带字符集参数时复用忽略 token 的原断言，上次临时回放 Base 失败，Head 通过。',
'0712-001':'pdoc 测了标题、目录与缓存，缺少 URL 自动链接的场景。',
'0784-002':'liquidctl 默认灯数和边界变更，需要检查下发数量而非只检查命令出现。',
'0938-000':'jc 的用户组解析方式变化，优先核查带空格的名称是否合法。'}
full=[r for r in te if int(r['n']) and int(r['changed']) and r['cfg']==r['changed']]
miss=[r for r in full if int(r['fp'])==0]
clean=[r for r in miss if not int(r['ff'])+int(r['pf'])+int(r['errors'])]
assert (len(full),len(miss),len(clean))==(182,88,8) and set(issues)=={r['id'] for r in clean}
write('TE全覆盖无翻转复核',[dict(id=r['id'],repo=r['repo'],n=r['n'],head_failed_or_error=int(r not in clean),note=issues.get(r['id'],'含失败或错误，暂不认定为单纯输入不足')) for r in miss])
print('SG',len(sm),collections.Counter(r['repo'] for r in sm),collections.Counter(g for g,z in labels.values()))
print('TE',len(full),len(miss),len(clean),len({r['repo'] for r in miss}),collections.Counter(r['repo'] for r in miss).most_common(5))
print('SG complete',sum(r['hit'] and float(r['hit'])==1 or False for r in sg))
print('coverage totals checked')

