# BlindCourt 智能体实现核对

[审计报告](智能体框架实现审计-12-21.md) · [独立检查](audit.py) · [含 Z3 的结果](独立核验Z3-12-21.json) · [默认环境结果](独立核验默认-12-21.json) · [源码指纹](源码指纹-12-21.txt)

在保存本轮 blindcourt 源码及历史归档的 work2 根目录中执行以下命令。可将 python3 换为加载 Z3 5.5.0 的虚拟环境解释器。

```bash
D=diagnostics/20261221-141409-BlindCourt智能体框架实现审计
sha256sum -c "$D/源码指纹-12-21.txt"
python3 -B -m unittest discover -s blindcourt/tests -v
PYTHONPATH=. python3 -B "$D/audit.py"
```

脚本打印核对结果，退出码仅反映脚本能否执行，逐项判断看 meets。无本地 .work 历史记录时会略过对应历史题。四题还依赖本地 benchmark 提示及元数据。只发布脚本、结果与文件指纹。归档校验在本目录运行 `sha256sum -c 归档核验-12-21.txt`。
