"""Run the enabled Codex InsightPro CLI without hard-coding a plugin version."""
import json
import os
from pathlib import Path
import subprocess
import sys


def skill_dir():
    listing = subprocess.run(
        ["codex", "plugin", "list", "--marketplace", "insightpro", "--json"],
        check=True, capture_output=True, text=True, timeout=30,
    )
    for item in json.loads(listing.stdout)["installed"]:
        if item["pluginId"] == "insightpro@insightpro" and item["enabled"]:
            home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
            root = home / "plugins/cache/insightpro/insightpro" / item["version"]
            return root.resolve() / "skills/insightpro"
    raise SystemExit("InsightPro 未安装或已禁用。请记录检索缺口。")


if __name__ == "__main__":
    try:
        skill = skill_dir()
        cli = skill / "scripts/insightpro_cli.py"
        if not cli.is_file() or not (skill / "SKILL.md").is_file():
            raise SystemExit(f"InsightPro 插件文件缺失，请核查 {skill}")
        if sys.argv[1:] == ["--skill-dir"]:
            print(skill)
        else:
            os.execv(sys.executable, [sys.executable, "-B", str(cli), *sys.argv[1:]])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"无法定位 InsightPro，尚未执行检索。{exc}") from exc
