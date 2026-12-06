"""Test Click completion and parse it through the public type conversion API."""
from enum import Enum
import json

import click

from stage1_probe import click_cases, verdict


class Color(Enum):
    BLUE = "external-blue"
    BLACK = "external-black"
    RED = "external-red"


class StringMode(str, Enum):
    TEXT = "DisplayText"
    TREE = "DisplayTree"
    JSON = "DisplayJson"


PARAM = click.Option(["--color"])
COMMAND = click.Command("base")
NORMAL = click.Context(COMMAND)
PREFIXED = click.Context(COMMAND, token_normalize_func=lambda token: "tag_" + token if not token.startswith("tag_") else token)


class PrefixedChoice(click.Choice):
    def normalize_choice(self, choice, ctx):
        value = super().normalize_choice(choice=choice, ctx=ctx)
        return value if value.startswith("enum_") else "enum_" + value


def enum_suggestions(choice, ctx, fragment):
    output = []
    items = choice.shell_complete(ctx, PARAM, fragment)
    for item in items:
        parsed = verdict(lambda item=item: choice.convert(item.value, PARAM, ctx))
        output.append([item.value, parsed])
    return output


def string_suggestions(choice, ctx, fragment):
    return [item.value for item in choice.shell_complete(ctx, PARAM, fragment)]


def cases():
    prior_text, prior_enum = click_cases()
    kept = {f"from_stage1:{key}": fn for mapping in (prior_text, prior_enum) for key, fn in mapping.items()}
    kept.update({
        "string_case_insensitive_empty": lambda: string_suggestions(click.Choice(["B", "Blue", "Ärger"], False), NORMAL, ""),
        "string_case_sensitive_exact_prefix": lambda: string_suggestions(click.Choice(["Blue", "Black"]), NORMAL, "B"),
        "string_case_sensitive_lower_prefix": lambda: string_suggestions(click.Choice(["Blue", "Black"]), NORMAL, "b"),
        "string_ctx_preserve_display": lambda: string_suggestions(click.Choice(["Blue", "Black"], False), PREFIXED, "b"),
        "string_ctx_empty_fragment": lambda: string_suggestions(click.Choice(["Blue", "Black"], False), PREFIXED, ""),
        "string_completion_no_match": lambda: string_suggestions(click.Choice(["Blue", "Black"], False), NORMAL, "z"),
    })
    new = {
        "enum_sensitive": lambda: enum_suggestions(click.Choice(Color), NORMAL, "B"),
        "enum_sensitive_lower": lambda: enum_suggestions(click.Choice(Color), NORMAL, "b"),
        "enum_insensitive_caps": lambda: enum_suggestions(click.Choice(Color, False), NORMAL, "B"),
        "enum_empty_fragment": lambda: enum_suggestions(click.Choice(Color), NORMAL, ""),
        "string_enum_contains_member_names": lambda: enum_suggestions(click.Choice(StringMode, False), NORMAL, "t"),
        "enum_context_normalization": lambda: enum_suggestions(click.Choice(Color, False), PREFIXED, "tag_b"),
        "enum_subclass_normalization": lambda: enum_suggestions(PrefixedChoice(Color, False), NORMAL, "enum_b"),
        "enum_unmatched_prefix": lambda: enum_suggestions(click.Choice(Color, False), NORMAL, "z"),
    }
    return kept, new


if __name__ == "__main__":
    old, new = cases()
    print(json.dumps({"old": {k: verdict(v) for k, v in old.items()},
                      "new": {k: verdict(v) for k, v in new.items()}}, sort_keys=True))
