"""Run archived transform argument and mask components with fixed valid CSV inputs."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import tempfile
import csv


def load_harness(path):
    spec = importlib.util.spec_from_file_location("dpipe_native", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trail(steps, round_id):
    return json.loads((steps / f"round-{round_id}/agent/trajectory.json").read_bytes())


def step(trace, num):
    return next(x for x in trace["steps"] if x["step_id"] == num)


def call(trace, num, ordinal=0):
    return step(trace, num)["tool_calls"][ordinal]["arguments"]["keystrokes"]


def body(raw, file, marker):
    return re.search(rf"(?ms)^cat >>? {re.escape(file)} << '{marker}'\n(.*?)^{marker}$", raw)[1]


def function(src, name):
    return re.search(rf"(?ms)^func {name}\(.*?^\}}", src)[0]


def replace_once(src, old, new):
    assert src.count(old) == 1, old
    return src.replace(old, new)


SHARED = r'''
func read(input string) ([][]string, error) {
    in, err := os.Open(input)
    if err != nil { return nil, err }
    defer in.Close()
    return csv.NewReader(in).ReadAll()
}
func write(output string, rows [][]string) error {
    out, err := os.Create(output)
    if err != nil { return err }
    defer out.Close()
    w := csv.NewWriter(out)
    w.WriteAll(rows)
    return w.Error()
}
'''

DOUBAO_DRIVER = r'''
type RecipeOp struct {
    Op string
    Column string
    Method string
    As string
}
type Table struct {
    Header []string
    Rows [][]string
}
func colIndex(header []string, value string) int {
    for i, name := range header { if name == value { return i } }
    return -1
}
func Transform(input, recipe, output string, _ uint64) error {
    rows, err := read(input)
    if err != nil { return err }
    data, err := os.ReadFile(recipe)
    if err != nil { return err }
    var ops []RecipeOp
    if err := json.Unmarshal(data, &ops); err != nil { return err }
    table := &Table{Header: rows[0], Rows: rows[1:]}
    for _, op := range ops {
        if op.Op != "mask" { return fmt.Errorf("unmodeled operation: %s", op.Op) }
        table, err = applyMask(table, op)
        if err != nil { return err }
    }
    return write(output, append([][]string{table.Header}, table.Rows...))
}
func main() { runTransform(os.Args[2:]) }
'''

DEEPSEEK_DRIVER = r'''
type CSVData struct {
    Headers []string
    Rows [][]string
    ColMap map[string]int
}
func buildColMap(header []string) map[string]int {
    m := make(map[string]int)
    for i, name := range header { m[name] = i }
    return m
}
func transform(args []string) error {
    fs := flag.NewFlagSet("transform", flag.ExitOnError)
    input := fs.String("input", "", "input path")
    recipe := fs.String("recipe", "", "recipe path")
    output := fs.String("output", "", "output path")
    fs.Uint64("seed", 0, "seed")
    fs.Parse(args)
    rows, err := read(*input)
    if err != nil { return err }
    raw, err := os.ReadFile(*recipe)
    if err != nil { return err }
    var ops []map[string]interface{}
    if err := json.Unmarshal(raw, &ops); err != nil { return err }
    data := &CSVData{Headers: rows[0], Rows: rows[1:], ColMap: buildColMap(rows[0])}
    for _, opMap := range ops {
        op, _ := opMap["op"].(string)
        switch op {
        MASK_CASE
        default:
            return fmt.Errorf("ERROR: invalid recipe: unknown op %s", op)
        }
        if err != nil { return fmt.Errorf("ERROR: invalid recipe: %v", err) }
    }
    return write(*output, append([][]string{data.Headers}, data.Rows...))
}
func main() {
    if err := transform(os.Args[2:]); err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
}
'''


def reconstruct(deep_steps, doubao_steps):
    old = trail(doubao_steps, 2)
    r9 = trail(doubao_steps, 9)
    r10 = trail(doubao_steps, 10)
    prior = function(body(call(old, 37), "main.go", "EOF"), "runTransform")
    later = function(body(call(r10, 25), "main.go", "EOF"), "runTransform")
    assert 'seed := fs.Uint64("seed", 0, "Random seed")' in prior
    assert 'fs.Uint64("seed"' not in later and '*outputPath, 0)' in later
    restored = replace_once(later, "    fs.Parse(args)", '    seed := fs.Uint64("seed", 0, "Random seed")\n    fs.Parse(args)')
    restored = replace_once(restored, "*outputPath, 0)", "*outputPath, *seed)")
    assert restored == prior
    doubao_mask = function(body(call(r9, 40), "mask.go", "ENDF"), "applyMask")
    assert "case \"mask\":" in call(r9, 44)
    common = '\nimport ("encoding/csv"; "encoding/json"; "flag"; "fmt"; "os"; "crypto/sha256";'
    prefix = "package main\n" + common
    doubao = {stage: prefix + ")\n" + SHARED + DOUBAO_DRIVER + wrapper + "\n" + doubao_mask
              for stage, wrapper in (("round9", prior), ("round10", later), ("restored", restored))}
    deep9, deep10 = [trail(deep_steps, idx) for idx in (9, 10)]
    branch_edit = shlex.split(call(deep9, 63))[2]
    assert 'case "mask":' in branch_edit and "data, err = applyMask(data, opMap)" in branch_edit
    branch = 'case "mask":\ndata, err = applyMask(data, opMap)'
    assert call(deep9, 43).startswith("cp main.go main.go.bak && cp impl.go impl.go.bak")
    assert call(deep10, 38).strip() == "cp impl.go.bak impl.go"
    for record in deep10["steps"]:
        for tc in record.get("tool_calls", []):
            if record["step_id"] > 38:
                assert 'applyMask' not in tc.get("arguments", {}).get("keystrokes", "")
    deep_mask = function(body(call(deep9, 49), "transforms_new.go", "EOF"), "applyMask")
    deep = {stage: prefix + ' "encoding/hex")\n' + SHARED
                   + DEEPSEEK_DRIVER.replace("MASK_CASE", branch if stage != "round10" else "") + deep_mask
            for stage in ("round9", "round10", "restored")}
    return {"deepseek": deep, "doubao": doubao}


CSV = "id,email\n1,alice@example.com\n2,bob@test.org\n3,\n"
VALUES = {"full": ["****", "****", ""],
          "partial": ["al***om", "bo***rg", ""],
          "hash": [hashlib.sha256(a.encode()).hexdigest()[:8] for a in ("alice@example.com", "bob@test.org")] + [""]}


def probe(native, sdk, work, model, stage, case, seeded, repeat):
    (work / "input.csv").write_text(CSV)
    op = {"op": "mask", "method": case if case != "bad_column" else "full",
          "column": "missing" if case == "bad_column" else "email", "as": "masked"}
    (work / "recipe.json").write_text(json.dumps([op]))
    args = ["/app/dpipe", "transform", "--input", "input.csv", "--recipe", "recipe.json", "--output", "out.csv"]
    if seeded:
        args += ["--seed", "0"]
    output = native.run(work, sdk, args)
    dest = work / "out.csv"
    records = list(csv.reader(dest.read_text().splitlines())) if dest.is_file() else None
    reason = next((name for clause, name in (
        ("unknown op mask", "unknown_mask"), ("flag provided but not defined: -seed", "seed_rejected"),
        ("column missing not found", "missing_column"),
    ) if clause in output.stderr), "success" if output.returncode == 0 else "unexpected_error")
    if stage == "round10" and model == "deepseek":
        expected = "unknown_mask"
    elif stage == "round10" and model == "doubao" and seeded:
        expected = "seed_rejected"
    else:
        expected = "success" if case != "bad_column" else "missing_column"
    assert reason == expected, (model, stage, case, seeded, output.stderr)
    code = {"unknown_mask": 1, "seed_rejected": 2, "missing_column": 1, "success": 0}[reason]
    assert output.returncode == code
    if reason == "success":
        assert records[0] == ["id", "email", "masked"]
        assert [row[:2] for row in records[1:]] == list(csv.reader(CSV.splitlines()))[1:]
        assert [row[2] for row in records[1:]] == VALUES[case]
    else:
        assert records is None
    return {"model": model, "version": stage, "case": case, "with_seed": seeded, "repeat": repeat,
            "exit": code, "output_exists": records is not None, "reason": reason, "rows": records}


def main(args):
    native = load_harness(args.previous)
    sources = reconstruct(args.deepseek, args.doubao)
    counts, runs = {}, []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for model, versions in sources.items():
            build = root / model
            build.mkdir()
            for stage, source in versions.items():
                src = build / "main.go"
                src.write_text(source)
                counts[f"{model}/{stage}"] = native.sha(src)
                native.check(native.run(build, args.sdk, ["/go/bin/go", "build", "-trimpath", "-o", "dpipe", "main.go"]))
                for case in (*VALUES, "bad_column"):
                    for seeded in (True, False):
                        for repeat in range(1, 4):
                            with tempfile.TemporaryDirectory(dir=tmp) as run:
                                work = Path(run)
                                shutil.copy2(build / "dpipe", work)
                                runs.append(probe(native, args.sdk, work, model, stage, case, seeded, repeat))
    args.output.write_text(json.dumps({"runs": runs, "builds": counts}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("deepseek", "doubao", "sdk", "previous", "output"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
