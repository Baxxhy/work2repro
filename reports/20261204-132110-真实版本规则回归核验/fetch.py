from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import io,tarfile,sys,requests
root=Path(sys.argv[1])
revs=['c52d2b30465ace6d11f54c01b6ea30419a94b5ef','cc0c65cb43537491ba468da1ba9b9f49c932d9eb','cb21fc7b9e07f79987d6bc1f9a3d31f46eb46a92','3223f8ca4ed2b2aa431c7ff9e526f6e543dea2f4','e99b37eae68da4016d8d015452a3c031e5d75e5d','5984e3b25f4fdee64aad20e98668c402f7ed5041']
def fetch(rev):
    r=requests.get('https://codeload.github.com/pypa/packaging/tar.gz/'+rev,timeout=60);r.raise_for_status()
    with tarfile.open(fileobj=io.BytesIO(r.content)) as t:
        t.extractall(root,filter='data')
with ThreadPoolExecutor(6) as pool:list(pool.map(fetch,revs))
