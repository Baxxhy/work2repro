from pathlib import Path
import shutil
r=Path(__file__).resolve().parent/"ws/repo"
p=Path("/root/Baxxhy/work2/reproductions/coupon-20261203/delete_fixture/ws/repo")
shutil.copytree(p/"config",r/"config",dirs_exist_ok=True)
shutil.copy2(p/".env.test_cached",r/".env.test_cached")
s=r/"config/services_test.yaml"
text=s.read_text()
assert text.count("../_bench/services.yml")==1
s.write_text(text.replace("../_bench/services.yml","../src/Sylius/Behat/Resources/config/services.php"))
