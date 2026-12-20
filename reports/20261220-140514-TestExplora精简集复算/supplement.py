from pathlib import Path as P
import os,shutil,subprocess as sp,sys
from deps import root,dst
def install():
 # acstore is distributed as sdist, reuse a wheel built in an earlier isolated container
 d=dst/'storage'
 d.mkdir(exist_ok=True)
 if not (d/'.ready').exists():
  shutil.copytree(root/'6ac047855d883787',d,copy_function=os.link,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.ready','.lock'))
  (d/'.ready').touch()
 # Adapt console-script interpreter to Python inside the container
 for name in ['mypy','black']:
  path=dst/'nbqa'/'bin'/name
  if path.read_bytes().startswith(b'#!/root/'):
   tmp=path.with_suffix('.new')
   tmp.write_bytes(b'#!/usr/local/bin/python\n'+path.read_bytes().split(b'\n',1)[1])
   tmp.chmod(0o755);tmp.replace(path)
 env=dict(os.environ,UV_CACHE_DIR=str(root/'cache'),UV_NATIVE_TLS='true',UV_LINK_MODE='hardlink',UV_PYTHON_DOWNLOADS='never',UV_HTTP_TIMEOUT='90')
 sp.run(['repair/tools/bin/uv','pip','install','--no-build','--python-version','3.11','--default-index','https://pypi.org/simple','--target',str(dst/'babel'),'Babel==2.16.0'],env=env,check=True)
if __name__=='__main__':install()
