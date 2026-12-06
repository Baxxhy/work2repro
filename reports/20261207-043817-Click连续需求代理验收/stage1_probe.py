"""Fixed hidden API probes for retained behavior and three release-backed additions."""
import argparse
from enum import Enum
import json


def verdict(thunk):
    try:
        result = thunk()
        if isinstance(result, Enum):
            result = {"enum": type(result).__name__, "name": result.name}
        return {"value": json.loads(json.dumps(result))}
    except Exception as exc:
        return {"error": type(exc).__name__}


def packaging_cases():
    from packaging.specifiers import SpecifierSet
    from packaging.utils import canonicalize_version
    from packaging.version import Version

    old = {
        f"default:{text}": lambda text=text: canonicalize_version(text)
        for text in ("1", "0.0.0", "001.04.000", "1!4.0.0RC02", "5.02.0.post03",
                     "2.0.0.dev04", "2.0.0+Alpha_05", "not a version", "  v1.2.0  ")
    }
    old["old_version_instance"] = lambda: canonicalize_version(Version("3.0.0b2+ABC"))
    old["old_specifier_consumer"] = lambda: sorted(str(SpecifierSet(">=1.0.0,<2.0.0")).split(","))
    new = {
        f"retain:{text}": lambda text=text: canonicalize_version(text, strip_trailing_zero=False)
        for text in ("3.20.0", "0.0.0", "001.04.000", "1!4.0.0RC02", "5.02.0.post03",
                     "2.0.0.dev04+Alpha_05", "unrecognized!")
    }
    new["use_true"] = lambda: canonicalize_version("4.2.0.0", strip_trailing_zero=True)
    new["new_version_instance"] = lambda: canonicalize_version(Version("3.0.0b2"),
                                                               strip_trailing_zero=False)
    return old, new


def more_cases():
    from more_itertools import sort_together

    old = {
        "empty": lambda: sort_together([]),
        "empty_columns": lambda: sort_together([[], []]),
        "truncate": lambda: sort_together([[3, 1, 4], ["c", "a"]]),
        "truncate_empty": lambda: sort_together([[3, 1, 4], []]),
        "positional_signature": lambda: sort_together([[3, 1], ["b", "a"]], (0,), None, True),
        "stable_equal_keys": lambda: sort_together([[3, 3, 1], ["z", "x", "a"]]),
        "negative_key_index": lambda: sort_together([[3, 1], ["z", "a"]], key_list=(-1,)),
        "multiple_keys": lambda: sort_together([[3, 1, 4], [0, 1, 0], ["c", "z", "a"]], (1, 2)),
        "key_function_single": lambda: sort_together([["Z", "b"], [8, 1]], key=str.casefold),
        "key_function_multiple": lambda: sort_together([[3, 1], [7, 4], ["a", "c"]],
                                          (0, 1), lambda a, b: b - a),
        "one_shot_sources": lambda: sort_together(iter([iter([3, 1]), iter(["z", "a"])])),
        "negative_key_out_of_bounds": lambda: sort_together([[3, 1]], key_list=(-2,)),
    }
    new = {
        "strict_unequal": lambda: sort_together([[4, 1], ["c"]], strict=True),
        "strict_unequal_inverse": lambda: sort_together([[4], ["c", "a"]], strict=True),
        "strict_unequal_generators": lambda: sort_together(iter([iter([4, 1]), iter(["c"])]),
                                                           strict=True),
        "strict_empty_vs_nonempty": lambda: sort_together([[], [3]], strict=True),
        "strict_equal": lambda: sort_together([[4, 1], ["c", "a"]], strict=True),
        "strict_false": lambda: sort_together([[4, 1], ["c"]], strict=False),
        "strict_no_columns": lambda: sort_together([], strict=True),
        "strict_with_key": lambda: sort_together([["Z", "b"], [8, 1]], key=str.casefold,
                                                  reverse=True, strict=True),
    }
    return old, new


def click_cases():
    import click
    from click.testing import CliRunner

    class Color(Enum):
        BLUE = "something else"
        RED = "not its command-line name"

    param = click.Option(["--color"])
    command = click.Command("base")
    normal = click.Context(command)
    token = click.Context(command, token_normalize_func=lambda s: s.replace("-", "_"))

    def metavar(choice):
        import inspect
        if "ctx" in inspect.signature(choice.get_metavar).parameters:
            return choice.get_metavar(param, normal)
        return choice.get_metavar(param)

    def run_cli(choices, value):
        @click.command()
        @click.option("--value", type=choices, required=True)
        def main(value):
            click.echo(value.name if isinstance(value, Enum) else value)

        r = CliRunner().invoke(main, ["--value", value])
        return [r.exit_code, r.output.strip()]

    def complete(choices, fragment):
        return [item.value for item in choices.shell_complete(normal, param, fragment)]

    class FoldSeparators(click.Choice):
        def normalize_choice(self, choice, ctx):
            return super().normalize_choice(choice=choice, ctx=ctx).replace("-", "_")

    old = {
        "string_value": lambda: click.Choice(["Blue", "RED"]).convert("Blue", param, normal),
        "string_casefold": lambda: click.Choice(["Straße", "RED"], False).convert("STRASSE", param, normal),
        "string_preserve_original": lambda: click.Choice(["Blue", "RED"], False).convert("red", param, normal),
        "string_context": lambda: click.Choice(["light-blue", "dark"]).convert("light_blue", param, token),
        "string_context_and_casefold": lambda: click.Choice(["Light-Blue", "Dark"], False).convert(
            "LIGHT_BLUE", param, token),
        "string_bad_parameter": lambda: click.Choice(["RED"]).convert("red", param, normal),
        "string_empty_choice": lambda: click.Choice(["", "BLUE"]).convert("", param, normal),
        "string_help": lambda: metavar(click.Choice(["Blue", "RED"])),
        "string_info": lambda: list(click.Choice(["Blue", "RED"]).to_info_dict()["choices"]),
        "string_completion": lambda: complete(click.Choice(["Blue", "Black", "Any"], False), "b"),
        "string_cli": lambda: run_cli(click.Choice(["Amber", "Ochre"], False), "amBER"),
    }
    new = {
        "enum_return": lambda: click.Choice(Color).convert("RED", param, normal),
        "enum_case_insensitive": lambda: click.Choice(Color, False).convert("bLuE", param, normal),
        "enum_value_not_name": lambda: click.Choice(Color).convert(Color.RED.value, param, normal),
        "integer_return": lambda: click.Choice([2, 3]).convert("2", param, normal),
        "generator_repeated": lambda: repeated(click.Choice(iter([3, 5])), param, normal),
        "new_normalizer_override": lambda: FoldSeparators(["a-b"]).convert("a_b", param, normal),
        "enum_cli": lambda: run_cli(click.Choice(Color, False), "blue"),
        "enum_help": lambda: metavar(click.Choice(Color)),
    }
    return old, new


def repeated(choice, param, ctx):
    return [choice.convert("5", param, ctx), choice.convert("3", param, ctx)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project")
    args = cli.parse_args()
    old, new = {"click": click_cases, "packaging": packaging_cases,
                "more-itertools": more_cases}[args.project]()
    print(json.dumps({"old": {k: verdict(check) for k, check in old.items()},
                      "new": {k: verdict(check) for k, check in new.items()}}, sort_keys=True))
