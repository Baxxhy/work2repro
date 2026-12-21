import unittest, sys, subprocess, json, tempfile
from pathlib import Path
from blindcourt import native
from blindcourt.complex_cases import span_gap, covers_span
from blindcourt.epistemic import _safe_eval_expr


class ComplexTests(unittest.TestCase):
    def run_case(self, code, value, channel="return", binding="1", sg=False):
        d = dict(
            code=code,
            w=dict(
                value_expr=value,
                observable=channel,
                input_binding=binding,
                target_symbol="target",
            ),
            sg=sg,
        )
        with tempfile.TemporaryDirectory() as root:
            proc = subprocess.run(
                ["python3", "-B", native.__file__],
                text=True,
                input=json.dumps(d),
                capture_output=True,
                timeout=25,
                cwd=root,
                check=True,
            )
            return json.loads(proc.stdout.splitlines()[-1])

    def test_fields(self):
        code = 'def target(x): return None\ndef test_fields():\n r=target(1)\n assert r.status==r["status"]=="ACTIVE" and r.child.n==2'
        for status, expected in [("ACTIVE", "pass"), ("OFF", "reject")]:
            value = "AttrProxy(" + repr(dict(status=status, child=dict(n=2))) + ")"
            self.assertEqual(_safe_eval_expr(value)[1].child.n, 2)
            self.assertEqual(
                self.run_case(code, value)["items"]["test_fields"][0], expected
            )
        self.assertFalse(_safe_eval_expr("AttrProxy(dict(a=run()))")[0])

    def test_exception(self):
        code = "import pytest\ndef target(x): return 1\ndef test_x():\n with pytest.raises(ValueError): target(1)"
        for value, status in [
            ('RaiseWitness("ValueError")', "pass"),
            ("'NO_RAISE'", "reject"),
            ('RaiseWitness("TypeError")', "reject"),
        ]:
            self.assertEqual(
                self.run_case(code, value, "exception")["items"]["test_x"][0], status
            )
        self.assertEqual(
            self.run_case(code, 'RaiseWitness("ValueError")', "exception", "2")[
                "items"
            ]["test_x"][0],
            "unknown",
        )

    def test_qualified(self):
        code = "import pytest, json\ndef target(x): return 1\ndef build_cases():yield dict(args=(1,),kwargs={})\ndef check_case(case):\n with pytest.raises(ValueError): target(*case['args'])"
        self.assertEqual(
            self.run_case(
                code, 'RaiseWitness("builtins.ValueError")', "exception", sg=True
            )["items"]["0"][0],
            "pass",
        )

    def test_gap(self):
        text = "Raises ValueError if cross=False and the lengths of the x and y lists don't match."
        one = [("target", "[1], [], cross=False")]
        gap = span_gap(text, one)
        self.assertEqual(gap["additional_lengths"], {"x": 3, "y": 1})
        additional = [("target", "[1,2,3], [1], cross=False")]
        self.assertTrue(covers_span(gap, additional))
        self.assertIsNone(span_gap(text, one + additional))
        self.assertIsNone(span_gap(text, [("target", "[1], [], cross=True")]))

    def test_source_and_frames(self):
        import os

        with tempfile.TemporaryDirectory() as td:
            cwd = os.getcwd()
            try:
                os.chdir(td)
                Path("api.py").write_text(
                    "import pkg\nclass Config:\n    cast: list[str]\ndef f():\n    r = pkg.solve()\n    return r['success']\n"
                )
                r = native.sources(
                    dict(
                        entries=["api.py:f", "../secret.py:g"],
                        frames=[["api.py", 5]],
                        errors="AttributeError: 'Config' object has no attribute 'cast'",
                    )
                )["lines"]
                self.assertTrue(any("list[str]" in row[2] for row in r))
                self.assertTrue(any("['success']" in row[2] for row in r))
                self.assertLessEqual(len(r), 50)
            finally:
                os.chdir(cwd)
