from pathlib import Path as P
import concurrent.futures as cf,os,subprocess as sp
root=P('/root/lby-docker/tex-repair')
dst=root/'lite517'
packages={'cookie':'jinja2-time binaryornot click','nbqa':'mypy==1.11.2 black==24.8.0','plot':'hvplot geoviews','stats':'statsmodels scikit-learn mpmath pandas<3 numpy<2 scipy<1.14','pillow':'pillow<11','db':'Django<5','html':'html5lib','arrow':'pyarrow<17 numpy<2','agent':'anthropic','slug':'python-slugify','storage':'acstore','proc':'psutil'}
def job(k):
 d=dst/k
 if (d/'.ready').exists():return
 log=P('lite517')/(k+'.log')
 os.environ.update(UV_CACHE_DIR=str(root/'cache'),UV_NATIVE_TLS='true',UV_LINK_MODE='hardlink',UV_PYTHON_DOWNLOADS='never',UV_HTTP_TIMEOUT='45',UV_HTTP_RETRIES='1',UV_CONCURRENT_DOWNLOADS='4')
 with log.open('w') as f:
  for source in [['--offline'],['--default-index','https://pypi.org/simple'],['--default-index','https://mirrors.aliyun.com/pypi/simple']]:
   cmd=['repair/tools/bin/uv','pip','install','--no-build','--python-version','3.11','--target',str(d),*source,*packages[k].split()]
   if sp.run(cmd,stdout=f,stderr=sp.STDOUT,timeout=400).returncode==0:
    (d/'.ready').touch()
    print(k,'ready',flush=True);return
 print(k,'check log',flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(job,packages))
