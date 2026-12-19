"""Provide the PDF renderer for the two Matplotlib testbeds missing it."""
import hashlib, io, tarfile
from pathlib import Path

def ensure_pdf_renderer(container):
    executable = "/opt/miniconda3/envs/testbed/bin/gs"
    rc, _ = container.exec_run(["bash","-c","source /opt/miniconda3/bin/activate testbed && gs --version"])
    if rc == 0:
        return {"status":"ALREADY_AVAILABLE","changes":[]}
    bundle=Path(__file__).with_name("gs-full.tar.gz").read_bytes()
    if hashlib.sha256(bundle).hexdigest()!="f27d0c98f6c595691cbc7fae10161730687e70d8a11ebea883e7a6eea3902e0d":
        raise RuntimeError("Unrecognized Ghostscript runtime")
    rc,_=container.exec_run(["mkdir","-p","/opt/bench-gs"])
    if rc or not container.put_archive("/opt/bench-gs",bundle):
        raise RuntimeError("Ghostscript staging failed")
    command=b'#!/bin/sh\nLD_LIBRARY_PATH=/opt/bench-gs/lib exec /opt/bench-gs/gs -I/opt/bench-gs/share/Resource/Init:/opt/bench-gs/share/lib:/opt/bench-gs/share/Resource/Font -sGenericResourceDir=/opt/bench-gs/share/Resource/ -sICCProfilesDir=/opt/bench-gs/share/iccprofiles/ "$@"\n'
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode="w") as tar:
        info=tarfile.TarInfo("gs")
        info.size=len(command)
        info.mode=0o755
        tar.addfile(info,io.BytesIO(command))
    if not container.put_archive("/opt/miniconda3/envs/testbed/bin",buf.getvalue()):
        raise RuntimeError("Ghostscript wrapper staging failed")
    code, output=container.exec_run([executable,"--version"])
    if code or output.strip()!=b"9.55.0":
        raise RuntimeError(f"Unexpected Ghostscript probe {output!r}")
    return {"status":"REPAIRED","changes":["Ghostscript 9.55.0 from verified Ubuntu 22.04 testbed"]}
