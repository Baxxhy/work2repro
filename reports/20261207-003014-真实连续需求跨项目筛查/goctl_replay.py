"""Replay offline Go API generation for normal and annotated event routes."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HEAD = '''syntax = "v1"

type Request {
    Message string `json:"message"`
}

type Response {
    Result string `json:"result"`
}
'''
TAGS = ("v1.8.2", "v1.9.0", "v1.9.2")


def api(stream, request):
    annotation = "@server (\n    sse: true\n)\n" if stream else ""
    parameter = " (Request)" if request else ""
    return HEAD + f'''
service demo {{
    @handler Status
    get /status returns (Response)
}}

{annotation}service demo {{
    @handler Probe
    post /probe{parameter} returns (Response)
}}
'''


def replay(binary, with_stream, with_request, local_templates, compile_tag=None):
    with tempfile.TemporaryDirectory(prefix="goctl-acceptance-") as path:
        root = Path(path)
        source = root / "demo.api"
        source.write_text(api(with_stream, with_request))
        go_module = "module acceptance.example/demo\n\ngo 1.22\n"
        if compile_tag:
            go_module += f"\nrequire github.com/zeromicro/go-zero {compile_tag}\n"
        (root / "go.mod").write_text(go_module)
        templates = str(root / "templates")
        if local_templates:
            subprocess.run([str(binary), "template", "init", "--home", templates], cwd=root, check=True,
                           text=True, capture_output=True, timeout=15)
        command = [str(binary), "api", "go", "--api", str(source), "--dir", str(root), "--home", templates]
        result = subprocess.run(command, text=True, capture_output=True, check=False, cwd=root, timeout=15,
                                env={**os.environ, "NO_COLOR": "1"})
        if result.returncode:
            return {"exit": result.returncode, "stderr": result.stderr.replace(str(root), "<fixture>").strip(),
                    "stdout": result.stdout.replace(str(root), "<fixture>").strip()}
        files = list(root.glob("internal/**/*.go"))
        lookup = {f.stem: f.read_text() for f in files}
        response = {}
        for name in ("probe", "status"):
            handler = lookup[f"{name}handler"]
            logic = lookup[f"{name}logic"]
            response[name] = {"parses_request": "httpx.Parse" in handler, "uses_channel": "chan " in handler,
                              "logic_uses_channel": "chan<-" in logic or "chan " in logic,
                              "passes_channel": bool(re.search(r"l\." + name.title() + r"\([^)]*\bclient\b", handler)),
                              "logic_mentions_request": bool(re.search(r"types\.Request\b", logic))}
        observation = {"exit": 0, "registers_sse": "rest.WithSSE()" in lookup["routes"], **response}
        if compile_tag:
            check = subprocess.run(["go", "test", "-mod=mod", "-p", "3", "-run", "^$", "./..."], cwd=root,
                                   text=True, capture_output=True, check=False, timeout=420)
            diagnostics = [line for line in check.stderr.splitlines()
                           if "not enough arguments" in line or "assignment mismatch" in line or "error" in line]
            observation["compile_exit"] = check.returncode
            observation["compile_diagnostics"] = diagnostics[:8]
        return observation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    parser.add_argument("--compile-controls", action="store_true")
    args = parser.parse_args()
    rows = []
    for version in TAGS:
        if args.compile_controls and version == TAGS[0]:
            continue
        binary = (args.builds / version / "goctl").resolve()
        reported = subprocess.check_output([str(binary), "--version"], text=True).strip()
        for stream in (False, True):
            for request in (False, True):
                if args.compile_controls and not (stream and request):
                    continue
                for local_templates in (False, True):
                    rows.append({"module_tag": version, "version_command": reported, "stream": stream,
                                 "request": request, "local_templates": local_templates,
                                 **replay(binary, stream, request, local_templates,
                                          compile_tag=version if args.compile_controls else None)})
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
