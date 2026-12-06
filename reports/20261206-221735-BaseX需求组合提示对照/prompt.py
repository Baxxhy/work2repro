import json

spec = """你在为一个历史版本的 XQuery 引擎编写排序验收测试。仅根据以下公开需求写测试。
- 旧版对序列和数组支持默认顺序和自定义排序键。新版在两种方法中都引入了可选字符串比较规则，入口为 fn:sort(items[, collation[, key]]) 和 array:sort(array[, collation[, key]])。
- 未指定比较规则（省略或传递空序列）时按 Unicode 码点比较字符串。传入 'http://basex.org/collation?lang=en;strength=primary' 时，英文 ASCII 字母按字母顺序比较并忽略大小写。
- 未指定排序键时使用 data#1。可使用一元键函数。比较规则应用到键的值。同一比较规则下相等的键须保持输入中的相对顺序。序列和数组均须保留所有原成员。
- fn:sort 返回序列，array:sort 返回数组；如果需要观察数组成员，可用 array:flatten。测试查询请自行包装为单个以逗号连接的字符串，例如 string-join((1,2) ! string(.), ',') 的结果为 1,2。
- 使用自包含 XQuery 3.1 测试，无文件、网络、外部资源或环境依赖，不执行命令。最多 4 条，每项提供十足可执行的 query 和完整 expected 字符串。只返回 JSON 对象 {"cases":[{"query":"...","expected":"..."}]}。
"""
instructions = [
    "请按你的判断选择最能验证此次需求变更的测试。",
    "请优先组合新引入选项与原有的默认行为、自定义参数。让每组输入能实际区分你选择检查的规则，并将区分结果写进断言。",
]
print(json.dumps([spec + "\n" + text for text in instructions for _ in range(3)], ensure_ascii=False, indent=2))
