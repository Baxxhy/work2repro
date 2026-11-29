"""用冻结的步骤函数对照两种起始文档、库原版和单行变异版。"""
import argparse
import inspect
import json
import runpy
import textwrap
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import docx
from docx import Document
from docx.oxml.document import CT_Body


PARTS = ("header", "even_page_header", "first_page_header",
         "footer", "even_page_footer", "first_page_footer")
CASE = "676d56c1c72dc4237805"
MUTANT = "5d6e664690271921"


def main(repo, out):
    prior = repo / "reports/20261124-165900-ISSTA需求测试选题/已有断言反例核验-11-24.py"
    load_leaf = runpy.run_path(str(prior))["load_leaf"]
    task_dir = repo / "results/test-generation-20261114/req2test/tasks" / CASE
    source = task_dir / "generated/features/steps/doc_add_section.py"
    mutation_log = repo / "reports/pass-nonkill-20261116/evidence" / CASE / "surviving-mutants.json"
    mutant, = json.loads(mutation_log.read_text())
    assert mutant["id"] == MUTANT
    original = CT_Body.add_section_break
    code = textwrap.dedent(inspect.getsource(original))
    assert code.count(mutant["original"]) == 1 and mutant["mutated"] == "pass"
    namespace = dict(original.__globals__)
    exec(compile(code.replace(mutant["original"], mutant["mutated"]), "<in-memory docx variant>", "exec"), namespace)
    variant = namespace["add_section_break"]
    given = load_leaf(source, "given_document_with_headers_and_footers", {"Document": Document})
    when = load_leaf(source, "when_add_section", {})
    checks = {part: load_leaf(source, f"then_{part}_linked_to_previous", {}) for part in PARTS}
    observations = []
    for kind in ("original", "single_mutation"):
        for setup in ("frozen", "explicit_content"):
            with patch.object(CT_Body, "add_section_break", variant) if kind == "single_mutation" else nullcontext():
                ctx = SimpleNamespace()
                given(ctx)
                section = ctx.document.sections[0]
                if setup == "explicit_content":
                    for part in PARTS:
                        getattr(section, part).paragraphs[0].text = f"seed {part}"
                before = len(section._sectPr.xpath("w:headerReference|w:footerReference"))
                when(ctx)
                outcomes = {}
                for part, test in checks.items():
                    try:
                        test(ctx)
                    except AssertionError:
                        outcomes[part] = False
                    else:
                        outcomes[part] = True
                observations.append(dict(implementation=kind, fixture=setup, references_before=before,
                                         passed=sum(outcomes.values()), total=len(outcomes), assertions=outcomes))
    assert CT_Body.add_section_break is original
    assert [(r["references_before"], r["passed"]) for r in observations] == [(0,6),(6,6),(0,6),(6,0)]
    result = dict(task="python-docx/features/doc-add-section.feature:16", installed_python_docx=docx.__version__,
                  mutant_id=MUTANT, generated_steps_sha256=sha256(source.read_bytes()).hexdigest(),
                  local_library_method_sha256=sha256(code.encode()).hexdigest(), observations=observations)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("repository", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    main(args.repository, args.output)
