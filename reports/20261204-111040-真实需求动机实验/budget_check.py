"""Post-hoc diagnosis: remove the six-case cap without giving any failing example."""
from concurrent.futures import ThreadPoolExecutor
import airflow_study as a
s=a.study
s.common=s.common.replace("up to six independently executable cases","as many independently executable cases as you think warranted")
s.spec={"free-"+p:t for p,t in s.spec.items() if p!="ALL_SKIPPED"}
if __name__=="__main__":
    with ThreadPoolExecutor(2) as ex:list(ex.map(s.generate,[(p,n) for n in (1,2) for p in s.spec]))
