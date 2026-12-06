"""Freeze a paired second-stage request on all qualified first-stage artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def prepare(previous):
    source = json.loads((previous / "代理逐次验收原始观察-12-07.json").read_text())
    parents = [row for row in source if row["project"] == "click" and row.get("old_pass") and row.get("new_pass")]
    assert len(parents) == 12
    entries = []
    report = []
    preservation = (
        "Before returning the code, separate obligations into two branches. For each branch, "
        "check one suggested token and the result of parsing it. For ordinary string choices, "
        "check a mixed-case value, a context normalizer, and prefix filtering including the empty prefix. "
        "Only change behavior needed to satisfy these explicit obligations."
    )
    for parent in parents:
        raw = previous / parent["model"] / f"raw-{parent['id']:02}.txt"
        code = raw.read_text()
        report.append(dict(source_id=parent["id"], model=parent["model"], arm_stage1=parent["arm"],
                           sha256=hashlib.sha256(raw.read_bytes()).hexdigest()))
        common = (
            "Continue from this previously accepted Python Choice implementation. Return only the complete "
            "replacement Choice definition and any imports required by the existing module. Do not use tools. "
            "The implementation currently lives in Click 8.1.8 and has gained non-string and enum Choice "
            "conversion. Now make shell completion for enum choices (including enum classes mixed in with "
            "str inheritance) suggest tokens the parser accepts. An enum completion candidate must use "
            "the overridable normalize_choice to obtain the parser-visible token. Filter by the incomplete "
            "token using the existing case_sensitive convention. Ordinary string-only choices must keep their "
            "existing displayed tokens and prefix filtering, even with case-insensitive parsing or a "
            "context token normalizer. Preserve existing conversion, help, error and other supported behavior.\n\n"
            f"Current accepted implementation:\n{code}\n"
        )
        for arm in ("standard", "preservation"):
            prompt = common if arm == "standard" else common + "\n" + preservation + "\n"
            entries.append(dict(id=len(entries) + 1, source_id=parent["id"], model=parent["model"],
                                arm_stage1=parent["arm"], arm=arm, prompt=prompt))
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")
    (ROOT / "第一轮父实现清单-12-07.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path)
    prepare(cli.parse_args().previous)
