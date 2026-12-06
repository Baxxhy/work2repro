"""Replay public Click and attrs behavior against pinned PyPI distributions."""
from importlib.metadata import version
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

VERSIONS = {
    "switch_group": ("click", "8.3.3", "8.4.0"),
    "pre_init": ("attrs", "25.3.0", "25.4.0"),
    "transformer_alias": ("attrs", "25.4.0", "26.1.0"),
}


def switch_group(case):
    import click
    from click.testing import CliRunner

    command = click.Command("choose")
    order = ("first", "second") if not case["reverse"] else ("second", "first")
    labels = {"first": False, "second": True} if case["boolean_values"] else {"first": "first", "second": "second"}
    for label in order:
        default = labels[label] if case["boolean_values"] else True
        selection = {"default": default} if case["explicit_default"] == label else {}
        option = click.Option([f"--{label}", "choice"], is_flag=True, flag_value=labels[label], **selection)
        command.params.append(option)

    def callback(choice):
        click.echo(json.dumps(choice))

    command.callback = callback
    args = [] if case["argument"] == "none" else ["--" + arg for arg in case["argument"].split("-")]
    result = CliRunner().invoke(command, args, env={})
    if result.exit_code != 0:
        raise RuntimeError(str(result.exception))
    return json.loads(result.output)


def pre_init(case):
    import attrs

    @attrs.define(slots=case["slots"])
    class Example:
        value: int = attrs.field(default=7, kw_only=case["keyword_only"])

        def __attrs_pre_init__(self, value):
            seen.append(value)

    seen = []
    instance = Example(value=11) if case["caller_value"] else Example()
    return {"pre_init": seen[0], "stored": instance.value}


def transformer_alias(case):
    import attrs

    seen = []

    def transformer(cls, fields):
        for attribute in fields:
            if attribute.name == "_value":
                seen.append(attribute.alias)
                if case["rename_in_transformer"]:
                    alias = f"wrapped_{attribute.alias}" if attribute.alias is not None else "unresolved"
                    attribute = attribute.evolve(alias=alias)
                yield attribute
            else:
                yield attribute

    kwargs = {"alias": "external"} if case["provided"] else {}
    cls = attrs.make_class("Example", {"_value": attrs.field(**kwargs)}, field_transformer=transformer)
    actual = attrs.fields(cls)._value.alias
    return {"seen": seen[0], "constructor": actual, "stored": cls(**{actual: 11})._value}


def schema():
    return {
        "switch_group": [{"reverse": reverse, "boolean_values": boolean, "explicit_default": default, "argument": arg}
                         for reverse, boolean, default, arg in product((False, True), (False, True),
                            ("first", "second"), ("none", "first", "second", "first-second", "second-first"))],
        "pre_init": [{"slots": slots, "keyword_only": keyword, "caller_value": caller}
                     for slots, keyword, caller in product((False, True), repeat=3)],
        "transformer_alias": [{"provided": provided, "rename_in_transformer": rename}
                              for provided, rename in product((False, True), repeat=2)],
    }


def authority(task, case):
    if task == "switch_group":
        label = case["explicit_default"] if case["argument"] == "none" else case["argument"].split("-")[-1]
        return label == "second" if case["boolean_values"] else label
    if task == "pre_init":
        value = 11 if case["caller_value"] else 7
        return {"pre_init": value, "stored": value}
    alias = "external" if case["provided"] else "value"
    chosen = f"wrapped_{alias}" if case["rename_in_transformer"] else alias
    return {"seen": alias, "constructor": chosen, "stored": 11}


def run(source, task, release, inputs):
    pkg = VERSIONS[task][0]
    archive = next(source.glob(f"{pkg}-{release}-*.whl"))
    target = source / f"{pkg}-{release}"
    if not target.exists():
        target.mkdir()
        with ZipFile(archive) as wheel:
            wheel.extractall(target)
    env = {**os.environ, "PYTHONPATH": str(target), "PYTHONDONTWRITEBYTECODE": "1"}
    response = subprocess.check_output(
        [sys.executable, __file__, "child", task, release, str(target)],
        env=env, input=json.dumps(inputs), text=True, timeout=30
    )
    return json.loads(response)


def run_child(task, release, location):
    pkg = VERSIONS[task][0]
    module = __import__(pkg)
    assert version(pkg) == release
    assert Path(module.__file__).resolve().is_relative_to(Path(location).resolve())
    for callback in (switch_group, pre_init, transformer_alias):
        if callback.__name__ == task:
            outputs = []
            for case in json.load(sys.stdin):
                try:
                    outputs.append({"value": callback(case)})
                except (TypeError, ValueError, AttributeError, RuntimeError, IndexError) as error:
                    outputs.append({"error": type(error).__name__, "detail": str(error)})
            print(json.dumps(outputs))
            return
    raise ValueError(task)


def main():
    source = Path(sys.argv[1]).resolve()
    results = {}
    for task, inputs in schema().items():
        package, prior, later = VERSIONS[task]
        old = run(source, task, prior, inputs)
        fixed = run(source, task, later, inputs)
        rows = []
        for case, before, after in zip(inputs, old, fixed, strict=True):
            intended = {"value": authority(task, case)}
            rows.append({"input": case, "before": before, "after": after,
                         "contract": intended, "fixed_conforms": after == intended})
        results[task] = {"package": package, "prior_version": prior, "later_version": later,
                         "observations": rows}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "child":
        run_child(*sys.argv[2:])
    else:
        main()
