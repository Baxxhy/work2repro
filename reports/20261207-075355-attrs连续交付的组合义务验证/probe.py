"""Observe public attrs behavior across construction phases without internal instrumentation."""
from itertools import product
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))

import attrs


def pre_init(slots, keyword_only, caller):
    trace = []

    @attrs.define(slots=slots)
    class Record:
        number: int = attrs.field(default=7, kw_only=keyword_only)

        def __attrs_pre_init__(self, number):
            trace.append(number)

    value = Record(number=11) if caller else Record()
    return {"seen": trace, "stored": value.number}


def combined(alias, form, slots, supplied):
    trace = {}
    events = []

    def transformer(cls, properties):
        trace["entered"] = [attribute.name for attribute in properties]
        for attribute in properties:
            if attribute.name != "_number":
                yield attribute
                continue
            trace["alias_seen"] = attribute.alias
            if form == "rename" and attribute.alias:
                attribute = attribute.evolve(alias="mapped_" + attribute.alias)
            yield attribute
            if form == "append":
                yield attrs.fields(Extra).tail.evolve(alias=None)

    def convert(value):
        events.append(["convert", value])
        return int(value)

    def validate(instance, attribute, value):
        events.append(["validate", value])
        if not isinstance(value, int):
            raise TypeError("number did not reach validation as int")

    @attrs.define
    class Extra:
        tail: int = 19

    options = {"alias": alias} if alias else {}

    class Record:
        _number: int = attrs.field(default="7", converter=convert, validator=validate, **options)

        def __attrs_pre_init__(self, *args, **kwargs):
            values = [*args, *kwargs.values()]
            events.append(["pre_init", *values])

    try:
        cls = attrs.define(Record, slots=slots, field_transformer=transformer if form != "none" else None)
        names = attrs.fields(cls)
        trace["constructor_alias"] = names._number.alias
        base_alias = alias or "number"
        # Fixed caller spelling. Do not consult the evaluated implementation
        # for an argument name when validating that name.
        expected = "mapped_" + base_alias if form == "rename" else base_alias
        instance = cls(**{expected: "11"}) if supplied else cls()
        trace["stored"] = instance._number
        if form == "append":
            trace["tail"] = instance.tail
    except (TypeError, ValueError, AttributeError, AssertionError, SyntaxError) as error:
        trace["error"] = type(error).__name__
    trace["events"] = events
    return trace


def main():
    assert root in Path(attrs.__file__).resolve().parents
    cases = {}
    for slots, keyword_only, supplied in product((False, True), repeat=3):
        name = f"pre:{int(slots)}:{int(keyword_only)}:{int(supplied)}"
        cases[name] = pre_init(slots, keyword_only, supplied)
    for alias, form, slots, supplied in product(
        (None, "external"), ("none", "observe", "rename", "append"), (False, True), (False, True)
    ):
        name = f"join:{alias or 'auto'}:{form}:{int(slots)}:{int(supplied)}"
        cases[name] = combined(alias, form, slots, supplied)
    print(json.dumps(cases, sort_keys=True))


if __name__ == "__main__":
    main()
