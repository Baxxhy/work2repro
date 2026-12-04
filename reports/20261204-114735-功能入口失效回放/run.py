"""Replay tests only in a disposable checkout. Exports diagnostics and TRX outcomes."""
from pathlib import Path
import os,json,re,subprocess,sys,xml.etree.ElementTree as ET
from collections import Counter
P=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
sdk=Path(sys.argv[2]).resolve()
assert root.is_dir() and root!=P
tests=root/"src/CoreWCF.Http/tests"
project=tests/"CoreWCF.Http.Tests.csproj"
src=root/"src/CoreWCF.Primitives/src"
generated=tests/"ReqStudyGenerated.cs"
def call(tag,selector):
    trx=root/f"{tag}.trx"
    args=[str(sdk),"test",str(project),"--no-restore","-f","net9.0","-p:TestTargetFrameworks=net9.0","-p:PreviewDotNetTfm=net9.0","-p:NuGetAudit=false","--filter",selector,"--logger",f"trx;LogFileName={trx}"]
    ret=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
    lines=ret.stdout.splitlines()
    errors=[l.replace(str(root),"<project>") for l in lines if re.search(r'(error (?:CS|MSB)|Failed!|Passed!|Failed to)',l)]
    results=[]
    if trx.exists():
        for t in ET.parse(trx).getroot().findall(".//{*}UnitTestResult"):
            results.append(dict(test=t.get("testName"),outcome=t.get("outcome"),message=(t.findtext(".//{*}Message") or "")[:1500]))
    record=dict(code=ret.returncode,errors=errors,results=results)
    (P/f"{tag}.json").write_text(json.dumps(record,indent=2))
    print(tag,ret.returncode,[(x['test'].split('.')[-1],x['outcome']) for x in results],errors[:1],flush=True)
    return record
if sys.argv[3] in ("baseline","retry"):
    retry=sys.argv[3]=="retry"
    assert not generated.exists()
    for i in (1,2):
        try:
            generated.write_text(json.loads((P/(f"retry{i}-{i}.json" if retry else f"CoreWCF-{i}.json")).read_text())["source"])
            call(f"luna{i}-"+("retry" if retry else "reference"),"FullyQualifiedName~PathProbe.GeneratedTests")
        finally:generated.unlink(missing_ok=True)
elif sys.argv[3] in ("controls","pairs"):
    pairs=sys.argv[3]=="pairs"
    if pairs:
        assert not generated.exists()
        pieces=[]
        for n in (1,2):
            text=json.loads((P/f"retry{n}-{n}.json").read_text())["source"]
            text=text.replace("[ServiceContract]","[System.ServiceModel.ServiceContract]").replace("[OperationContract]","[System.ServiceModel.OperationContract]")
            text,count=re.subn(r"builder.AddService<(\w+)>\(\);",r"builder.AddService<\1>(o => o.DebugBehavior.IncludeExceptionDetailInFaults = true);",text)
            assert count==1
            text=text.replace("Assert.Throws<System.ServiceModel.FaultException>", "Assert.ThrowsAny<System.ServiceModel.FaultException>")
            pre,body=text.split("namespace PathProbe;")
            pieces.append("namespace PathProbe"+str(n)+" {\n"+pre+body+"\n}")
        generated.write_text("\n".join(pieces))
        call("pair-reference","FullyQualifiedName~PathProbe")
    paths={"startup":src/"CoreWCF/Description/ServiceDescription.cs","request":src/"CoreWCF/Dispatcher/DependencyInjectionWithLegacyFallbackInstanceProvider.cs","wording":src/"Resources/Strings.resx"}
    for variant,path in paths.items():
        original=path.read_bytes()
        if variant=="wording":
            new,count=re.subn(rb'(<data name="SFxNoDefaultConstructor"[^>]*>\s*<value>).*?(</value>)',rb"\g<1>Unable to activate service type '{0}'.\g<2>",original,flags=re.S)
        else:
            new,count=re.subn(rb'(SR.Format\(SR.SFxNoDefaultConstructor, )(typeof\(TService\)\.FullName|_serviceType\.FullName)',rb'\g<1>"Unknown"',original)
        assert count==1,(variant,count)
        try:
            path.write_bytes(new)
            call(("pair-" if pairs else "control-")+variant,"FullyQualifiedName~PathProbe" if pairs else "FullyQualifiedName~ServiceTypeErrorMessageTests")
        finally:path.write_bytes(original)
    if pairs:generated.unlink()
elif sys.argv[3]=="diagnose":
    assert not generated.exists()
    for n in (1,2):
        s=json.loads((P/f"retry{n}-{n}.json").read_text())["source"]
        s=s.replace("[ServiceContract]","[System.ServiceModel.ServiceContract]").replace("[OperationContract]","[System.ServiceModel.OperationContract]")
        for stage in ("contract","detail"):
            if stage=="detail":
                s,count=re.subn(r"builder.AddService<(\w+)>\(\);",r"builder.AddService<\1>(o => o.DebugBehavior.IncludeExceptionDetailInFaults = true);",s)
                assert count==1
            try:
                generated.write_text(s)
                call(f"diag-{n}-{stage}","FullyQualifiedName~PathProbe.GeneratedTests")
            finally:generated.unlink(missing_ok=True)
