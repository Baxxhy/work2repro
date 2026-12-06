"""Measure conditional field omission and retained JSON conversion for address values."""
from ipaddress import IPv4Address, IPv6Address
from itertools import product
import json

import pydantic
from pydantic import Field, create_model
from pydantic_core import PydanticSerializationError


def evaluate(value_kind, policy, value, serialize_as_any):
    tests = {"text": (str, "source"), "v4": (IPv4Address, "192.0.2.1"),
             "v6": (IPv6Address, "2001:db8::1")}
    kind, wire_value = tests[value_kind]
    if policy:
        amount = Field(exclude_if=lambda v: v == 0)
    else:
        amount = Field()
    Reading = create_model("Reading", origin=(kind, ...), amount=(int, amount))
    item = Reading(origin=wire_value, amount=value)
    expected = {"origin": wire_value}
    if not policy or value != 0:
        expected["amount"] = value
    try:
        result = json.loads(item.model_dump_json(serialize_as_any=serialize_as_any))
        observed = {"success": True, "result": result}
    except PydanticSerializationError as err:
        observed = {"success": False, "result": None, "error": type(err).__name__}
    return {"input": {"kind": value_kind, "omit_zero": policy, "amount": value, "duck": serialize_as_any},
            "expected": {"success": True, "result": expected}, "observed": observed}


def main():
    rows = [evaluate(*case) for case in product(("text", "v4", "v6"), (False, True), (0, 9), (False, True))]
    print(json.dumps({"version": pydantic.__version__, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
