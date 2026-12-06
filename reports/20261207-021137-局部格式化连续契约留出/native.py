"""Replay benign formatter invocations via the public CLI and record localized obligations."""
from argparse import ArgumentParser
import ast
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

VERSIONS = {"black": ("23.10.1", "23.11.0", "24.2.0", "24.3.0"),
            "prettier": ("1.3.1", "1.4.0", "1.15.3", "1.16.0")}
PY_LINES = ("alpha=[1,2]", "beta=[3,4]", "gamma=[5,6]")


def black_cases():
    for padding, style, window in product((False, True), ("clean", "dirty"),
                                          ("whole", "first", "middle", "last", "tail", "after")):
        lines = PY_LINES if style == "dirty" else tuple(f"{chr_name} = [{a}, {a + 1}]"
                                                        for chr_name, a in zip(("alpha", "beta", "gamma"), (1, 3, 5)))
        source = "\n".join(lines) + ("\n\n" if padding else "\n")
        selection = {"whole": None, "first": (1, 1), "middle": (2, 2), "last": (3, 3),
                     "tail": (3, 4), "after": (4, 4)}[window]
        args = ["--quiet"] + ([] if selection is None else ["--line-ranges", f"{selection[0]}-{selection[1]}"])
        selected = (1, 2, 3) if selection is None else range(selection[0], min(selection[1], 3) + 1)
        expected = [style == "dirty" and i in selected for i in (1, 2, 3)]
        yield {"padding": padding, "style": style, "window": window}, source, args, expected


def js_fixture(kind, width, spaced):
    n = {"tiny": 5, "long": 45}[width]
    pad = " " if spaced else ""
    target = (f'  const target{pad}={pad}{{\n'
              '    items: [\n'
              '      {\n'
              f'        first: "{n * "a"}",\n'
              f'        second: "{n * "b"}",\n'
              '      }\n'
              '    ]\n'
              '  };\n')
    if kind == "top":
        target = "\n".join(line[2:] for line in target.splitlines()) + "\n"
    outside = 'const outside={one:1,two:2};\n'
    source = outside + (target if kind == "top" else "run(() => {\n" + target + "});\n")
    return outside, target, source


def prettier_cases():
    for kind, width, spaced, window in product(("top", "nested"), ("tiny", "long"), (False, True),
                                              ("inside", "outside", "whole")):
        outside, target, source = js_fixture(kind, width, spaced)
        if window == "outside":
            bounds = (source.index("one"), source.index("two") + 2)
        elif window == "inside":
            pos = source.index("first")
            bounds = (pos, pos + 5)
        else:
            bounds = None
        args = ["--parser", "babylon"]
        if bounds is not None:
            args += ["--range-start", str(bounds[0]), "--range-end", str(bounds[1])]
        yield {"kind": kind, "width": width, "spaced": spaced, "window": window}, source, args, (outside, target)


def observe(project, version, install, work, source, argv, detail):
    filename = work / ("sample.py" if project == "black" else "sample.js")
    filename.write_text(source)
    if project == "black":
        cmd = [install / "venv/bin/python", "-m", "black", *argv, filename.name]
        env = {"PYTHONPATH": str(install / f"black-{version}"), "BLACK_CACHE_DIR": str(work / "cache")}
    else:
        cmd = [install / f"npm-{version}/node_modules/.bin/prettier", *argv, filename.name]
        env = None
    executed = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=15)
    output = filename.read_text() if project == "black" else executed.stdout
    if executed.returncode != 0:
        return {"accept": False}, output, executed.stderr
    if project == "black":
        assert ast.dump(ast.parse(output)) == ast.dump(ast.parse(source))
        lines = output.splitlines()
        touched = [a != b for a, b in zip(source.splitlines()[:3], lines[:3], strict=True)]
        observed = {"accept": True, **dict(zip(("first_changed", "middle_changed", "last_changed"), touched, strict=True))}
        return observed, output, executed.stderr
    outside, target = detail
    target_line = next((l for l in output.splitlines() if "const target" in l), "")
    return {"accept": True, "outside_changed": not output.startswith(outside),
            "target_changed": target not in output, "target_multiline": "{" in target_line
            and "first:" not in target_line}, output, executed.stderr


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--project", choices=tuple(VERSIONS))
    args = parser.parse_args()
    items = {}
    with TemporaryDirectory() as work_path:
        work = Path(work_path)
        for project in (args.project,) if args.project else VERSIONS:
            factory = black_cases if project == "black" else prettier_cases
            rows = []
            for inputs, source, cli, detail in factory():
                by_version = {}
                for version in VERSIONS[project]:
                    observable, output, stderr = observe(project, version, args.install, work, source, cli, detail)
                    by_version[version] = {"observed": observable, "output": output, "stderr": stderr}
                rows.append({"input": inputs, "source": source, "cli": cli, "outcomes": by_version})
                if project == "black":
                    rows[-1]["expected_changes"] = detail
            items[project] = rows
    args.destination.write_text(json.dumps(items, indent=2) + "\n")


if __name__ == "__main__":
    main()
