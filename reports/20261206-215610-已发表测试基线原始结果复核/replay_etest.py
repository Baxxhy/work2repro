"""Recompute E-Test and FAST++ classification scores from the official archived predictions."""
import argparse
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import re
from statistics import mean
import sys
import tarfile

LABELS = ("similar", "fixed", "buggy")


def scenario_key(row, category):
    return row["project"], row.get("bug id") or row["bug"], category

TABLE = ("macro_precision", "macro_recall", "macro_f1", "similar_f1", "fixed_f1", "buggy_f1", "unseen_f1")


def metrics(rows):
    confusion = Counter(rows)
    assert rows and {gold for gold, _ in rows} == set(LABELS)
    precision, recall, f1 = [], [], []
    for label in LABELS:
        tp = confusion[label, label]
        actual = sum(count for (true, _), count in confusion.items() if true == label)
        predicted = sum(count for (_, guess), count in confusion.items() if guess == label)
        precision.append(tp / predicted if predicted else 0)
        recall.append(tp / actual)
        f1.append(2 * tp / (actual + predicted))
    return [mean(precision), mean(recall), mean(f1), *f1, mean(f1[1:])]


def etest(archive):
    repetitions = defaultdict(list)
    with tarfile.open(archive, "r:gz") as data:
        for item in data:
            match = re.fullmatch(r"E-Test/(repetition[123])/t2/(?:[^/]+/)?scenario_votes.csv", item.name)
            if item.isfile() and match:
                rows = csv.DictReader(io.TextIOWrapper(data.extractfile(item), encoding="utf-8-sig"))
                repetitions[match[1]].extend((scenario_key(row, row["truth"]), row["scenario"]) for row in rows)
    assert set(repetitions) == {"repetition1", "repetition2", "repetition3"}
    return dict(sorted(repetitions.items()))


def fastr(archive):
    with tarfile.open(archive, "r:gz") as data:
        rows = csv.DictReader(io.TextIOWrapper(data.extractfile("plotdata/fastr_classification_20250121_101917.csv")))
        return [(scenario_key(row, row["target_scenario"]), row["classified_scenario"]) for row in rows]


def read_vanilla(archive):
    with tarfile.open(archive, "r:gz") as data:
        rows = []
        for item in data:
            if not item.isfile() or not item.name.endswith("/scenario_votes.csv"):
                continue
            truth = item.name.split("/")[-2].rsplit("_", 1)[-1]
            assert truth in LABELS
            prediction = csv.DictReader(io.TextIOWrapper(data.extractfile(item), encoding="utf-8-sig"))
            rows.extend((scenario_key(row, truth), row["scenario"]) for row in prediction)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path)
    parser.add_argument("--shared", action="store_true", help="restrict to common project/issue/class keys")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["method", "run", "rows", "truth_similar", "truth_fixed", "truth_buggy", *TABLE])
    repetitions = etest(args.files / "etest-temp.tar.gz")
    all_rows = {
        **{("E-Test", run): values for run, values in repetitions.items()},
        ("FAST++", "published_predictions"): fastr(args.files / "DataAnalysis__plotdata.tar.gz"),
        ("GPT-4o vanilla", "published_predictions"): read_vanilla(args.files / "etest-gpt4o.tar.gz"),
        ("Llama3 8B vanilla", "published_predictions"): read_vanilla(args.files / "etest-llama8.tar.gz"),
    }
    available = {}
    for variant, records in all_rows.items():
        values = dict(records)
        assert len(values) == len(records)
        available[variant] = values
    shared = set.intersection(*(set(values) for values in available.values()))
    summaries = {}
    for (method, run), values in available.items():
        pairs = [(key[2], choice) for key, choice in values.items() if not args.shared or key in shared]
        counts = Counter(gold for gold, _ in pairs)
        score = metrics(pairs)
        if method == "E-Test":
            summaries[run] = score
        writer.writerow([method, run, len(pairs), *(counts[label] for label in LABELS), *score])
    writer.writerow(["E-Test", "mean_of_repetitions", "", "", "", "",
                     *(mean(column) for column in zip(*summaries.values(), strict=True))])
