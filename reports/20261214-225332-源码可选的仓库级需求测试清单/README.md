# 源码可选的仓库级需求到测试核验

北京时间 2026-12-14 22:53:32 开始，2026-12-14 22:59:35 完成。修订上一轮将生成阶段仓库上下文设为必需的筛选方式。保留原归档。

[范围和结果](源码可选的仓库级需求到测试-12-14.md) · [来源表](项目与来源-12-14.tsv) · [逐文件核验](需求文件核验-12-14.tsv) · [统计校验](核验入口.py) · [校验输出](校验结果-12-14.txt)

[RESTestBench 论文表 3](https://arxiv.org/html/2604.25862v1)列 106 条，[仓库 README](https://github.com/casablancahotelsoftware/RESTestBench)中 RealWorld 列 26 条，三项相加只得 103。使用 GitHub 文件接口按论文编号逐一读取 [data/requirements](https://github.com/casablancahotelsoftware/RESTestBench/tree/master/data/requirements) 下三个服务的 requirement_编号.json 文件。确认 106 份均有明确和模糊两种非空文本，变异记录共 228 条，含 [RealWorld 第 29 条](https://github.com/casablancahotelsoftware/RESTestBench/blob/master/data/requirements/nestjs-realworld/requirement_29.json)。逐文件表保存读取时的对象 SHA，脚本仅复查统计。未检查论文编号之外的增量数据，未运行测试。项目与来源表中的规模单位不同，不作加总。
