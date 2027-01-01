from astropy.io.fits.column import _parse_ascii_tformat
from astropy.io.fits.verify import VerifyError
import re

target = _parse_ascii_tformat

_DEFAULTS = {"A": (1, 0), "I": (10, 0), "J": (15, 0), "E": (15, 7), "F": (16, 7), "D": (25, 17)}
_PATTERN = re.compile(r"\s*(?:([AIJ])([0-9]*)|([FED])([0-9]*)(?:\.([0-9]+))?)\s*", re.IGNORECASE)

def _decimal_value(text):
    value = 0
    for char in text:
        value = value * 10 + (ord(char) - 48)
    return value

def build_cases():
    yield {"args": ("A" + "9" * 5000,), "kwargs": {}}
    for s in ("A", "A1", "A0001", "A10", " a4 ", "i6", "j20", "I", "I6", "J", "F", "F1", "F8", "F8.0", "F8.2", "F2.1", "E12.5", "D25.17", "e9.0", "I0", "A0", "F0.2", "F4.4", "F3.9", "F1.0", "E.2", "X10", "", "A-2", "A+2", "F8.", "F.2", "F8.2x", "A10.2"):
        yield {"args": (s,), "kwargs": {}}
    for s in ("A", "I8", "F", "F8", "F8.2", "E12.5", "F0.2", "F3.3"):
        yield {"args": (s,), "kwargs": {"strict": True}}
    yield {"args": ("F8.2", True), "kwargs": {}}
    yield {"args": ("A8", True), "kwargs": {}}

def check_case(case):
    args, kwargs = case["args"], case["kwargs"]
    s = args[0]
    strict = args[1] if len(args) > 1 else kwargs.get("strict", False)
    m = _PATTERN.fullmatch(s) if isinstance(s, str) else None
    invalid = m is None
    if not invalid:
        if m.group(1) is not None:
            fmt, raw_width = m.group(1).upper(), m.group(2)
            raw_precision = None
            if strict and not raw_width:
                invalid = True
            width = _decimal_value(raw_width) if raw_width else _DEFAULTS[fmt][0]
            precision = 0
        else:
            fmt, raw_width, raw_precision = m.group(3).upper(), m.group(4), m.group(5)
            if strict and (not raw_width or raw_precision is None):
                invalid = True
            default_width, default_precision = _DEFAULTS[fmt]
            width = _decimal_value(raw_width) if raw_width else default_width
            precision = _decimal_value(raw_precision) if raw_precision is not None else (1 if raw_width else default_precision)
        invalid = invalid or width <= 0 or precision >= width
    if invalid:
        try:
            target(*args, **kwargs)
        except VerifyError:
            return
        except Exception as exc:
            raise AssertionError("invalid or ambiguous TFORM raised the wrong exception") from exc
        raise AssertionError("invalid or ambiguous TFORM was accepted")
    try:
        actual = target(*args, **kwargs)
    except Exception as exc:
        raise AssertionError("valid ASCII TFORM raised an exception") from exc
    assert actual == (fmt, width, precision), (s, actual, (fmt, width, precision))
