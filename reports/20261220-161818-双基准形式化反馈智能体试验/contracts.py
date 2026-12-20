"""Explicit finite contracts authored from NL, with no benchmark implementations."""
all_tasks={}
def task(k,pool,review,features,fn,description):
 rows=[[bool(x) for x in fn(*a)] for a in pool]
 all_tasks[k]=dict(pool=pool,review=review,faults=features.split(),witness=rows,contract=description)
# Each predicate is the finite difference domain of one candidate behavior fault.
for sid in ('S6','S9'):
 task(sid,[[False,'msg',4,1],[True,True,1,1],[False,'other',0,2],[True,'msg',0,2],[False,True,2,2],[True,'中文',7,1],[False,'中文',0,1],[True,True,0,2]], [0,3,4] if sid=='S6' else [0,2,7],
      '忽略默认值 忽略必填 忽略布尔开关 忽略消息开关 随后访问失效 零值绕过 非ASCII丢失',
      lambda d,w,v,r:[d,not d,w==True,w!=True,r>1,v==0 and (sid=='S6' or d),w=='中文'],
      '实例访问每次产生弃用警告并保留值' if sid=='S6' else '普通弃用字段从类访问触发AttributeError')
for sid in ('S15','S20','S21'):
 task(sid,[[False,1,False],[True,1,False],[False,2,True],[True,2,True],[False,0,False],[True,0,False],[False,3,True],[True,3,False]], [0,3,4] if sid!='S21' else [0,4,6],
      '丢弃显式值 别名路径遗漏 普通路径遗漏 非ASCII遗漏 默认或空列表错误 文档串或多例被截断',
      lambda alias,mode,doc:[mode>0,alias,not alias,mode==2,mode==0,(doc and mode>0 if sid=='S15' else mode==3)],
      {'S15':'计算字段描述显式优先，默认取文档串','S20':'序列化模式的计算字段标题','S21':'序列化模式的示例列表保留'}[sid])
task('S18',[[True,True,'cost'],[False,True,'cost'],[True,False,'X'],[False,False,'X'],[True,True,'中文'],[True,False,'unit cost'],[False,False,'中文'],[True,True,'unit cost']], [0,1,5],
 '忽略别名 总用别名 仅JSON正确 仅字典正确 空格处理错误 非ASCII处理错误',
 lambda by,j,s:[by,not by,by and not j,by and j,by and ' ' in s,by and not s.isascii()],'仅启用by_alias时用别名')
task('S12',[[3,0,3],[3,0,2],[0,0,0],[1,1,2],[1,1,1],[-2,2,0],[0,-1,0],[-3,0,-2]], [0,4,5],
 '总放行 总拒绝 比变换前值 变换后漏拒 零值跳过 大于等于 小于等于',
 lambda x,d,y:[x+d!=y,x+d==y,(x==y)!=(x+d==y),d and x+d!=y,y==0 and x+d!=y,x+d>y,x+d<y],'管道输出等于指定值')
task('S38',[['abc','bc'],['abc','x'],['abc',''],['abc','BC'],['abc','a'],['',''],['ab','abc'],['AaA','a']], [0,3,5],
 '总放行 总拒绝 忽略大小写 改为包含 空后缀失败 空输入失败 长后缀放行',
 lambda s,t:[not s.endswith(t),s.endswith(t),s.lower().endswith(t.lower())!=s.endswith(t),t in s and not s.endswith(t),not t,not s and not t,len(t)>len(s)],'大小写敏感的字符串后缀，包括空后缀')
task('0017',[['FooBar','foo_bar'],['_MyClass','my_class'],['X','x'],['Foo','foo'],['_FooBarBaz','foo_bar_baz'],['AThing','a_thing'],['',''],['_','']], [1,5,6],
 '保留前缀 丢单词 忽略第三词 空输入返回空串 不切词 丢单字符首词',
 lambda s,t:[s.startswith('_') and t,'_' not in t and t,t.count('_')>=2,not t,'_' in t,len(t)>1 and t[1]=='_'],'可选下划线的驼峰名转候选名列表，没有有效部分返回空列表')
task('0095',[['123',123],['45.67',45.67],['true',True],['FaLsE',False],['NoNe',None],['hello','hello'],['-12',-12],['-0.5',-0.5]], [3,4,7],
 '忽略布尔 忽略空值 忽略小数 忽略整数 只处理小写 负号丢失 错转普通字符串',
 lambda s,t:[type(t)==bool,t is None,type(t)==float,type(t)==int,s!=s.lower(),s.startswith('-'),type(t)==str],'解析数字及忽略大小写的关键字，并核验类型')
task('0254',[['😊',['😊']],['😊😊',['😊']],['hello',[]],['a😂😊😂',['😂','😊']],['',[]],['😊😂',['😊','😂']],['a👍b👍',['👍']],['😂😊👍😊',['😂','😊','👍']]], [2,3,7],
 '不去重 只返回首项 只处理开头 把空串当表情 只保留两个 误收文本',
 lambda s,t:[sum(s.count(c) for c in t)>len(t),len(t)>1,bool(t) and s[0] not in t,not s,len(t)>2,any(c.isascii() for c in s)],'无序、唯一且完整的表情列表')
task('0472',[['&amp;','&'],['abc','abc'],['&bogus;','&bogus;'],['&#65;','A'],['&#x41;','A'],['&amp','&amp'],['&bogus;&amp;','&bogus;&'],['&lt;&amp;&gt;','<&>']], [4,5,6],
 '不识别十进制 不识别十六进制 非法项丢失 缺终止符仍转换 只替换首项 裸文本误改 漏解命名项',
 lambda s,t:['&#65' in s,'&#x' in s,'bogus' in s,'&' in s and ';' not in s,s.count('&')>1,'&' not in s,'&amp;' in s],'只解码合法实体并保留其他文本')
task('0499',[[{'x':{'y':[10,20,30]}},['x','y',1],None,20],[{'x':{}},['x','z'],'absent','absent'],[{'x':0},['x'],1,0],[{'x':None},['x'],9,None],[{'x':[1]},['x',3],7,7],[{'x':None},['x','z'],0,0],[{'x':[2,3]},['x',-1],9,3],[{'x':{}},['x','z'],False,False]], [0,3,5],
 '只走首层 用默认替代假值 忽略缺键 默认值固定None 越界异常 类型异常 负索引失效',
 lambda c,p,d,t:[len(p)>1 and p[-1]!='z',not t and t!=d,p[-1]=='z' and c['x']=={},t==d and d!=None,p[-1]==3,p[-1]=='z' and c['x'] is None,p[-1]==-1],'存在时原样返回，缺键、索引或类型错误时返回指定默认值')
task('1232',[[6,3,False],[5,3,False],[5,3,True],[0,2,True],[4,2,True],[1,3,True],[1,3,False],[2,None,True]], [2,4,7],
 '丢尾块 忽略strict 拒绝整除 空流多一块 None大小未拒绝 首块不足漏拒 不足一块直接丢弃',
 lambda n,b,s:[b and n%b and not s,b and n%b and s,b and n>0 and not n%b and s,n==0,b==None and s,b and 0<n<b and s,b and 0<n<b and not s],'按大小连续分块，严格模式拒绝尾块不足和None大小')
task('1233',[[2,2,False],[2,3,False],[2,2,True],[2,3,True],[3,2,True],[0,0,False],[1,0,False],[0,1,True]], [0,4,7],
 '丢右侧多余项 丢左侧多余项 忽略迭代器不等长 忽略有长度不等长 空序列失败 不接受等长生成器',
 lambda a,b,g:[a<b,a>b,g and a!=b,not g and a!=b,min(a,b)==0,g and a==b],'等长产生元组，不等长引发UnequalIterablesError')
task('1397',[[0,'final',0,'1.2'],[3,'beta',2,'1.2.3b2'],[0,'dev',5,'1.2.dev5'],[1,'alpha',0,'1.2.1a0'],[0,'rc',1,'1.2rc1'],[2,'final',0,'1.2.2'],[1,'dev',2,'1.2.1.dev2'],[0,'alpha',2,'1.2a2']], [1,4,6],
 '保留零补丁 忽略补丁 alpha映射错 beta映射错 rc映射错 dev映射错 final加后缀',
 lambda n,s,i,t:[not n,n!=0,s=='alpha',s=='beta',s=='rc',s=='dev',s=='final'],'按公开五元组生成版本号，签名无参时绑定模块version_info')
