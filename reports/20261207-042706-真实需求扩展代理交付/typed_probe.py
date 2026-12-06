"""Supplementary observation of concrete return types in the fixed probes."""
import argparse
from enum import Enum
import json

import probe


def describe(value):
    if isinstance(value, Enum):
        return {"enum": type(value).__name__, "name": value.name}
    if isinstance(value, (tuple, list)):
        return {"type": type(value).__name__, "items": [describe(item) for item in value]}
    if isinstance(value, dict):
        return {key: describe(item) for key, item in value.items()}
    return {"type": type(value).__name__, "value": value}


def verdict(thunk):
    try:
        return {"value": describe(thunk())}
    except Exception as exc:
        return {"error": type(exc).__name__}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    old, new = {"click": probe.click_cases, "packaging": probe.packaging_cases,
                "more-itertools": probe.more_cases}[parser.parse_args().project]()
    print(json.dumps({"old": {k: verdict(check) for k, check in old.items()},
                      "new": {k: verdict(check) for k, check in new.items()}}, sort_keys=True))
