"""Evaluator-only readback for the two generated restore tests and a fixed-test crossover."""
import json
import sys
from pathlib import Path
from pilot import HELPER, prepare, apply, score, dump

root=Path(sys.argv[1]).resolve()
ctx=Path("src/Sylius/Behat/Context/Api/Admin/ManagingShippingMethodsContext.php")
for condition in ("restore","restore_fixture","crossover"):
    name="restore" if condition=="crossover" else condition
    cell=prepare(root/"probe"/condition,name)
    source="restore_fixture" if condition=="crossover" else condition
    answer=json.loads((root/source/"answer1.json").read_text())
    apply(cell,answer)
    repo=cell/"ws/repo"
    if condition=="crossover":
        a=json.loads((root/"restore/answer1.json").read_text())
        text=a["files"][0]["content"]
        block=text[text.index("    #[Given("):text.index("    #[Given(",text.index("    #[Given(")+1)]
        # Keep the passing test intact; add only the other completion's Given, with its original services/types.
        new=ctx.with_name("SetupReadbackContext.php")
        header=text[:text.index("final class")]
        (repo/new).write_text(header+"final class SetupReadbackContext implements Context {\n"+
            "public function __construct(private ObjectManager $shippingMethodManager) {}\n"+block+"}\n")
        import yaml
        lookup=repo/"behat_services.yml"
        y=yaml.safe_load(lookup.read_text())
        old=yaml.safe_load(a["files"][1]["content"])
        ref=next(v for v in old["services"].values() if isinstance(v,dict) and "arguments" in v)["arguments"]
        if isinstance(ref,dict):ref=ref["$shippingMethodManager"]
        else:ref=ref[0]
        y["services"][r"Sylius\Behat\Context\Api\Admin\SetupReadbackContext"]={"arguments":[ref]}
        lookup.write_text(yaml.safe_dump(y))
        target=repo/new
    else:target=repo/(HELPER if condition=="restore_fixture" else ctx)
    txt=target.read_text()
    pos=txt.index("$shippingMethod->setArchivedAt(new \\DateTime());",txt.index("function theShippingMethodIsArchival(") if condition=="restore_fixture" else 0)
    pos=txt.index("$this->shippingMethodManager->flush();",pos)+len("$this->shippingMethodManager->flush();")
    trace='''\n        $saved = $this->shippingMethodManager->getConnection()->fetchAssociative("SELECT code, archived_at FROM sylius_shipping_method WHERE code = ?", [$shippingMethod->getCode()]);
        file_put_contents('/r2t-state/trace.jsonl', json_encode(['stage'=>'after_setup','row'=>$saved])."\\n", FILE_APPEND);'''
    target.write_text(txt[:pos]+trace+txt[pos:])
    app=repo/"src/Sylius/Bundle/ApiBundle/Applicator/ArchivingShippingMethodApplicator.php"
    txt=app.read_text()
    needle="$data->setArchivedAt(null);"
    app.write_text(txt.replace(needle,'''file_put_contents('/r2t-state/trace.jsonl', json_encode(['stage'=>'restore_called','code'=>$data->getCode(),'was_archived'=>$data->getArchivedAt() !== null])."\\n", FILE_APPEND);
        '''+needle))
    result=score(cell,"probe")
    t=Path(json.loads((cell/"setup.json").read_text())["state"])/"trace.jsonl"
    dump(cell/"result.json",{"execution":result,"trace":[json.loads(l) for l in t.read_text().splitlines()] if t.exists() else []})
