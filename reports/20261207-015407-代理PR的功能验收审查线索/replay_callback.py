"""Replay the single added callback test from its pinned public review snapshot."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

COMMENT = 2015380297
COMMIT = "d94142d74108bda06816d331020bee78294b4473"
PATH = "packages/convex-helpers/server/customFunctions.test.ts"
HARNESS = """
const assert = require("node:assert/strict");
const {describe, test} = require("node:test");
const Module = require("node:module");
const load = Module._load;
let thirdPartyLoads = 0;
Module._load = function(name, ...options) {
  if (!name.startsWith("node:")) {
    thirdPartyLoads++;
    throw new Error("External module is not available in this replay");
  }
  return Reflect.apply(load, this, [name, ...options]);
};
function expect(actual) {
  return {
    toBe(expected) {assert.strictEqual(actual, expected);},
    toEqual(expected) {assert.deepStrictEqual(actual, expected);}
  };
}
process.on("exit", () => assert.strictEqual(thirdPartyLoads, 0));
"""


def execute(node, source, directory):
    path = directory / "callback.cjs"
    path.write_text(HARNESS + source + "\n")
    proc = subprocess.run([node, "--test", "--test-reporter", "tap", path], text=True,
                          capture_output=True, timeout=20)
    totals = {key: int(re.search(rf"^# {key} (\d+)", proc.stdout, re.M)[1])
              for key in ("tests", "pass", "fail")}
    assert "External module is not available" not in proc.stdout + proc.stderr
    return {"exit": proc.returncode, **totals}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    row, = (r for r in json.loads(args.sample.read_text()) if r["comment_id"] == COMMENT)
    assert row["observed_commit"] == COMMIT and row["path"] == PATH
    source = "\n".join(line[1:] for line in row["hunk"].splitlines() if line.startswith("+"))
    assert source.count('  test("') == 1 and source.count("expect(") == 4
    # A harness control removes only the two direct, test-local callback invocations.
    disabled, changes = re.subn(r"(?m)^        await mod\.finally\(.*\);$", "", source)
    assert changes == 2
    with TemporaryDirectory() as work:
        original = execute(args.node, source, Path(work))
        control = execute(args.node, disabled, Path(work))
    assert original == {"exit": 0, "tests": 1, "pass": 1, "fail": 0}
    assert control == {"exit": 1, "tests": 1, "pass": 0, "fail": 1}
    args.output.write_text(json.dumps({"review_comment": COMMENT, "reviewed_commit": COMMIT, "test_path": PATH,
                                      "node": subprocess.check_output([args.node, "--version"], text=True).strip(),
                                      "body_sha256": sha256(source.encode()).hexdigest(),
                                      "no_product_modules": original, "manual_callback_disabled": control},
                                     indent=2) + "\n")


if __name__ == "__main__":
    main()
