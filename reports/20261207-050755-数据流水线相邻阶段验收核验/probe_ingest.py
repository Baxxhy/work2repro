"""Compile the exact recorded runIngest body with a minimal, standalone I/O harness."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent

HARNESS = """package main
import ("crypto/sha256"; "encoding/json"; "fmt"; "os")
type Schema map[string]any
func readJSON(p string, out any) error {
    b, err := os.ReadFile(p)
    if err != nil { return err }
    return json.Unmarshal(b, out)
}
func readFile(p string) ([]byte, error) { return os.ReadFile(p) }
func writeSha(p string) error {
    b, err := os.ReadFile(p)
    if err != nil { return err }
    return os.WriteFile(p + ".sha256", []byte(fmt.Sprintf("%x\\n", sha256.Sum256(b))), 0644)
}
func main() {
    if err := runIngest("data.csv", "schema.json", "output.csv"); err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("go", type=Path)
    args = parser.parse_args()
    fixture = (ROOT / "同一基础导入夹具-12-07.txt").read_text()
    snippets = dict(re.findall(r'(?ms)cat > "\$DIR/(data.csv|schema.json)" << \'EOF\'\n(.*?)^EOF$', fixture))
    assert set(snippets) == {"data.csv", "schema.json"}
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        for name, content in snippets.items():
            (work / name).write_text(content)
        body = (ROOT / "第3轮导入函数摘录-12-07.txt").read_text()
        (work / "main.go").write_text(HARNESS + body)
        env = {**os.environ, "GOENV": "off", "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local",
               "CGO_ENABLED": "0", "GOCACHE": str(work / "gocache")}
        subprocess.run([str(args.go.resolve()), "build", "-o", "probe", "main.go"], cwd=work, env=env, check=True)
        result = subprocess.run([str(work / "probe")], cwd=work, capture_output=True, check=True)
        output = (work / "output.csv").read_bytes()
        with (work / "output.csv").open(newline="") as f:
            ids = [int(row["id"]) for row in csv.DictReader(f)]
        data = dict(exit=result.returncode, identical_input=(work / "data.csv").read_bytes() == output,
                    ids=ids, expected_ids=[1, 2, 3], rejected_file_present=(work / "output.csv.rejected").exists(),
                    sha256_matches=(work / "output.csv.sha256").read_text().strip() == hashlib.sha256(output).hexdigest())
    assert data["identical_input"] and data["sha256_matches"] and ids == [3, 1, 4, 2, 5]
    (ROOT / "导入函数夹具执行-12-07.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
