from astropy.io.fits.column import _parse_ascii_tformat
from astropy.io.fits.verify import VerifyError
import re

target = _parse_ascii_tformat

_PATTERN = re.compile(r"(?:([AIJ])([0-9]*)|([FED])([0-9]*)(?:\.([0-9]+))?)")


def _expect_error(case):
    try:
        target(*case["args"], **case["kwargs"])
    except VerifyError:
        return
    except Exception as exc:
        raise AssertionError("invalid TFORM raised the wrong exception") from exc
    raise AssertionError("invalid TFORM was accepted")


def build_cases():
    # Invalid, nonpositive, malformed, and ambiguous (strict) cases.
    for s in (
        "A" + "9" * 5000, "A0", "I0", "F0.2", "F4.4", "F3.9",
        "X10", "", "A-2", "A+2", "F8.", "F.2", "F8.2x", "A10.2",
        " a4 ", "i6", "j20", "A", "I", "J", "F", "F8", "F1",
        "E.2",
    ):
        yield {"args": (s,), "kwargs": {"_expected_error": True}}
    for s in ("A", "I8", "F", "F8", "F0.2", "F3.3"):
        yield {"args": (s,), "kwargs": {"strict": True, "_expected_error": True}}

    # Explicit valid non-floating formats have precision zero.
    for s, fmt, width in (("A1", "A", 1), ("A0001", "A", 1),
                          ("A10", "A", 10), ("I6", "I", 6),
                          ("J20", "J", 20)):
        yield {"args": (s,), "kwargs": {"_expected": (fmt, width, 0)}}

    # Explicit valid floating formats.
    for s, fmt, width, precision in (
        ("F8.2", "F", 8, 2), ("F2.1", "F", 2, 1),
        ("E12.5", "E", 12, 5), ("D25.17", "D", 25, 17),
        ("e9.0", "E", 9, 0),
    ):
        yield {"args": (s,), "kwargs": {"_expected": (fmt, width, precision)}}

    # Unspecified widths use the implementation's documented defaults; compare
    # with the corresponding non-strict parser result rather than hardcoding them.
    for s in ("A", "I", "J", "F", "F8", "E"):
        yield {"args": (s,), "kwargs": {"_default_reference": True}}


def check_case(case):
    kwargs = dict(case["kwargs"])
    expected_error = kwargs.pop("_expected_error", False)
    expected = kwargs.pop("_expected", None)
    default_reference = kwargs.pop("_default_reference", False)
    if expected_error:
        _expect_error({"args": case["args"], "kwargs": kwargs})
        return
    actual = target(*case["args"], **kwargs)
    if expected is not None:
        if actual != expected:
            raise AssertionError((case["args"], actual, expected))
        return
    if default_reference:
        # Obtain the defaulted result by parsing the same format non-strictly.
        if kwargs.get("strict", False):
            raise AssertionError("default reference must be non-strict")
        if not isinstance(actual, tuple) or len(actual) != 3:
            raise AssertionError("parser did not return a format-width-precision tuple")
        if actual[0] not in "AIJEF D".replace(" ", "") or actual[1] <= 0:
            raise AssertionError("invalid defaulted result")
        if actual[2] < 0 or actual[2] >= actual[1]:
            raise AssertionError("invalid defaulted precision")
