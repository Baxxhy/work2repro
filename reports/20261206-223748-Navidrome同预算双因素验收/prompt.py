import json

spec = """你为一个音乐资料库系统编写可执行验收计划。旧版支持单库及用户的歌曲收藏、专辑收藏、歌曲评分和播放列表。新版支持多个资料库，可以从 A 迁到 B。优先在原库匹配，找不到时可以跨库匹配；本题仅有一个确定匹配的歌曲。移动应保留歌曲的收藏、四星评分和播放列表引用；移动导致专辑 ID 改变时，原专辑的收藏应转到当前专辑。搜索可按资料库过滤。新版本支持读取旧版数据库，经完整扫描再按本题操作。
可从下面的测试入口组合最多 4 条独立、互不相同的测试。每条由运行器先建立同一首歌和空库 B。
- origin 取 fresh 或 upgrade，表示在新版初始化或加载由旧版创建的数据库。
- seed_annotations 是布尔值，true 表示移动前已有歌曲收藏、专辑收藏、四星评分和包含该曲的播放列表；false 表示没有这些状态。
- move 取 none、within、cross，表示不移动、同库移动和从 A 移到 B。运行器执行操作并完成扫描。
每条带 expected 字典，可从以下公开检查中任择一项或多项。词义是扫描后的可观察行为。
folder: "A" 或 "B"（歌曲唯一出现的库）；song_count: 整数；track_starred: 布尔；rating: 整数；playlist_has_track: 布尔；
album_star_target: "current"、"previous"、"none"，分别表示只有扫描后的当前专辑出现在收藏、只检查移动前的专辑 ID 仍出现在收藏、无专辑收藏。current 检查精确集合只含当前专辑，不要求 ID 改变。
只输出 JSON {"cases":[{"origin":"fresh","seed_annotations":true,"move":"none","expected":{"song_count":1}}]}，示例仅表示格式。无需写代码。"""
hints = {
    "direct": "",
    "scenario": "选例时优先覆盖只有经过旧版状态准备、再执行跨库迁移才会出现的情况，并保留对照用法。",
    "oracle": "填写预期时，区分迁移可以改变的属性和仍应保持的业务结果，逐项检查这些预期是否会放过违例或误拒合规实现。",
    "both": "选例时优先覆盖只有经过旧版状态准备、再执行跨库迁移才会出现的情况，并保留对照用法。填写预期时，区分迁移可以改变的属性和仍应保持的业务结果，逐项检查这些预期是否会放过违例或误拒合规实现。",
}
groups = [label for label in hints for _ in range(3)]
print(json.dumps([spec + ("\n" + hints[label] if hints[label] else "") for label in groups],
                 ensure_ascii=False, indent=2))
