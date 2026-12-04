from pathlib import Path
import json, subprocess,sys
from req2test import packs
root=Path(__file__).resolve().parent
ws=root/"ws"
p=ws/"repo"
setupfile=root/"setup.json"
path="features/shop/promotion/applying_promotion_coupon/applying_coupon_on_already_discounted_cart.feature"
if not setupfile.exists():
    p.mkdir(parents=True,exist_ok=True)
    setup=packs.setup_attempt("sylius","sylius/"+path+":19",str(ws),packs_dir="/root/lby-docker/req2test/user/benchmark/runtime-packs")
    subprocess.run(["tar","xzf",str(root/"upstream.tgz"),"-C",str(p),"--strip-components=1"],check=True)
    setupfile.write_text(json.dumps(setup))
setup=json.loads(setupfile.read_text())
cmd=sys.argv[1]
argv=packs._preflight_argv(setup,cmd)
import os, shutil,tempfile
if os.getuid()==0:
    pack=Path("/root/lby-docker/req2test/user/benchmark/runtime-packs/sylius")
    at=argv.index("--chdir")
    previous=Path("/root/Baxxhy/work2/reproductions/coupon-20261203/delete_fixture")
    for name,target in [("mysql-service.sh","services"),("isolated-run.sh","run")]:
        argv[at:at]=["--ro-bind",str(previous/name),"/r2t-rt/libexec/"+target]
    fresh=tempfile.TemporaryDirectory(prefix="isolated-db-",dir=root)
    shutil.copytree(pack/"state-template/mysql",fresh.name,dirs_exist_ok=True)
    argv[at:at]=["--bind",fresh.name,"/r2t-state/mysql"]
r=subprocess.run(argv,capture_output=True,text=True,timeout=600)
print(r.stdout+r.stderr);sys.exit(r.returncode)
