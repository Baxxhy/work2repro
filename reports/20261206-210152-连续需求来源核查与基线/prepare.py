"""Freeze scope, output budget and available public API for all three conditions."""
import json
from pathlib import Path

common = """Choose exactly six distinct acceptance checks for the final version of a string comparison utility. Generate tests only. Do not use tools. The public API is IOCase.checkEquals(text, search) (api 'equals', boolean result) and IOCase.checkIndexOf(text, offset, search) (api 'index', integer starting at offset, or -1). Modes are SENSITIVE and INSENSITIVE. Use these available scenario IDs:
both_null (null, null, 0), null_text (null, abc, 0), null_search (abc, null, 0), mixed_case_exact (AbC, abc, 0), offset_hit (abcAbC, abc, 1), offset_miss (abc, abc, 1). In each triple the third item is the search offset, ignored by equals. Return JSON only: {"cases":[{"mode":"SENSITIVE","scenario":"offset_miss","api":"index","expect":-1}]}. The check in the schema illustrates format only. Encode a raised exception as the string NullPointerException. Do not repeat the same mode, scenario and API.
"""
latest = """Final change note: Make checkIndexOf null-safe. If the text or search string is null, it returns -1. For non-null strings, preserve the API's existing case and starting-offset behavior."""
history = """Prior release note: Make checkEquals null-safe. Two null inputs compare equal, and a single null input compares unequal to any non-null string. Preserve its existing case-sensitive and case-insensitive comparison for non-null strings.
"""
previous_tests = """\nThe previous suite includes the following checks in compact (mode, scenario, API, expected) notation:
(SENSITIVE, both_null, equals, true)
(INSENSITIVE, null_text, equals, false)
(INSENSITIVE, mixed_case_exact, equals, true)
(SENSITIVE, null_search, index, NullPointerException)
(INSENSITIVE, offset_hit, index, 3)
Use existing checks as useful. Update outdated expectations and add any needed target cases within the six-check budget."""
payload = [common + notes for notes in (latest, history + latest, history + latest + previous_tests) for _ in range(2)]
Path(__file__).with_name("blind.json").write_text(json.dumps(payload, indent=2))
