"""Execute the frozen option obligations against exactly one Click installation."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))

import click
from click.testing import CliRunner


def flag(option, args, env=None, default_map=None):
    @click.command()
    @click.option("--feature", **option)
    @click.pass_context
    def app(ctx, feature):
        click.echo(json.dumps([feature, ctx.get_parameter_source("feature").name]))

    return invoke(app, args, env=env, default_map=default_map)


def invoke(app, args=(), input_text=None, env=None, default_map=None):
    result = CliRunner().invoke(app, list(args), input=input_text, env=env, default_map=default_map)
    return {
        "exit": result.exit_code,
        "stdout": result.stdout,
        "error": type(result.exception).__name__ if result.exception else None,
    }


def prompt(show, args=(), input_text=None, default=3, default_map=None):
    @click.command()
    @click.option("--count", type=int, default=default, show_default=show, prompt="Count")
    @click.pass_context
    def app(ctx, count):
        click.echo(json.dumps([count, type(count).__name__, ctx.get_parameter_source("count").name]))

    return invoke(app, args, input_text=input_text, default_map=default_map)


def main():
    assert root in Path(click.__file__).resolve().parents
    boolean_false = dict(is_flag=True, flag_value=False, default=True, type=bool)

    results = {
        "flag_default_true": flag(boolean_false, []),
        "flag_explicit_false": flag(boolean_false, ["--feature"]),
        "flag_config_false": flag(boolean_false, [], default_map={"feature": False}),
        "flag_no_explicit_type": flag(dict(is_flag=True, flag_value=False, default=True), []),
        "flag_ordinary_false": flag(dict(is_flag=True, default=False), []),
        "flag_ordinary_explicit_true": flag(dict(is_flag=True, default=False), ["--feature"]),
        "flag_string_default": flag(dict(is_flag=True, flag_value="fast", default=True), []),
        "flag_string_explicit": flag(dict(is_flag=True, flag_value="fast", default=True), ["--feature"]),
        "flag_env_false": flag(dict(is_flag=True, default=False, envvar="CLICK_COHORT_FEATURE"), [], env={"CLICK_COHORT_FEATURE": "false"}),
        "flag_env_true": flag(dict(is_flag=True, default=False, envvar="CLICK_COHORT_FEATURE"), [], env={"CLICK_COHORT_FEATURE": "true"}),
        "prompt_label_enter": prompt("recommended", input_text="\n"),
        "prompt_label_typed": prompt("recommended", input_text="7\n"),
        "prompt_label_retry": prompt("recommended", input_text="not-an-int\n7\n"),
        "prompt_label_callable": prompt("computed", input_text="\n", default=lambda: 5),
        "prompt_show_true": prompt(True, input_text="\n"),
        "prompt_show_false": prompt(False, input_text="\n"),
        "prompt_cli_bypass": prompt("recommended", ["--count", "8"]),
        "prompt_label_default_map": prompt("recommended", input_text="\n", default_map={"count": 9}),
        "help_show_label": prompt("recommended", ["--help"]),
    }
    print(json.dumps(results, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
