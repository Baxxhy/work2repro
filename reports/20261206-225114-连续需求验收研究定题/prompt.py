import json

spec = """根据下列用户需求写一条可直接执行的验收测试，覆盖旧数据库升级后跨资料库移动已有曲目。旧系统已有歌曲与专辑收藏、评分和播放列表。新版增加多资料库。一个可唯一识别的歌曲从资料库 A 移到 B，完成扫描后应只处于 B。原有歌曲收藏、评分、播放列表引用应保留。若专辑 ID 变化，原专辑收藏应跟随新的专辑。
运行器为每条独立测试准备空数据库、空目录 B，并把有标签的唯一 WAV 文件放在 A。标题 Acceptance Tone。无需提供路径与凭据。动作采用 JSON list，按顺序执行。只能使用以下白名单调用。运行器保证 start、scan 和 create_library 等待其自身的异步动作完成，升级保留同一工作目录和数据库。
- {"op":"start","version":"old"} 或 "new"。运行器正常创建或登录本机管理员，用于调用公开 API；切换版本停止上一进程。
- {"op":"scan"} 相当于发起 fullScan=true 并等待完成。
- {"op":"create_library","save":"lib"} 新版 POST /api/library 建立 B，绑定其 JSON 响应（其中 id 为 B 资料库 ID，可能为字符串）。默认 A 的 ID 为 1。
- {"op":"move"} 把准备的 WAV 从 A 移到 B。
- {"op":"call","name":"search3","params":{"query":"Acceptance Tone"},"save":"search"}。使用公开 Subsonic API，save 绑定去掉外层 subsonic-response 后的完整 JSON。可用 search3(query, musicFolderId 可选)，搜索数据在 searchResult3.song，各条提供 id、albumId、userRating 和 starred（有收藏时存在）。没有搜索结果时 song 字段可能省略。
- 其余可用调用同上：star(id 和/或 albumId)，setRating(id,rating)，createPlaylist(name,songId)，getPlaylists() 返回 playlists.playlist（每条 id,name），getPlaylist(id) 返回 playlist.entry（每条 id），getStarred2() 返回 starred2.song 与 starred2.album（都有 id，空列表可能省略），getMusicFolders() 返回 musicFolders.musicFolder，getSong(id) 返回 song。没有 params 时可写 {}。写接口可省略 save。
- 任何 params 值可用 {"ref":"变量名及 JMESPath 表达式"} 引用前面绑定，例如 {"ref":"search.searchResult3.song[0].id"}。禁止读原始实现或数据库。
- {"op":"assert","expr":"JMESPath 表达式","expected":任意JSON值} 严格相等，也可将 expected 写成上述 ref。JMESPath 可访问已绑定值，coalesce 使用 not_null，函数例如 length(not_null(search.searchResult3.song, `[]`))。JSON 字符串可直接放在 expected。
请输出 JSON 对象 {"steps":[...]}，最多 40 步。自己构造需要的前置业务状态、选择可观察结果并给出断言。"""
hints = (
    "",
    "先把需要从旧版带过去的状态真正写入并观察确认，再启动新版本；移动后独立确认目标操作已生效。",
    "仔细区分可变的对象标识与应保持的用户结果，明确每条断言观测的是迁移后的当前对象。",
    "先把需要从旧版带过去的状态真正写入并观察确认，再启动新版本；移动后独立确认目标操作已生效。仔细区分可变的对象标识与应保持的用户结果，明确每条断言观测的是迁移后的当前对象。",
)
print(json.dumps([spec + ("\n" + hint if hint else "") for hint in hints for _ in range(3)],
                 ensure_ascii=False, indent=2))
