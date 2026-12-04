"""Natural-language industrial scenario, diagnostic information availability."""
from concurrent.futures import ThreadPoolExecutor
import study
study.common="""Write a single step-by-step acceptance test for a postal handheld, including observable expected results for an international return. Use only the supplied material. Where a necessary detail is unknown, say so. Return a JSON array of steps (action and expected result). Do not use tools."""
base="""For the listed exceptional tax regions the handheld supports switching VAT treatment. The switch is displayed only for delivery bases configured for the special 18 percent change. Return consignments include domestic and international returns; this particular scenario is an international return."""
study.spec={"postal-basic":base,"postal-context":base+" Operations note: This handheld has a preparation mode VB and delivery mode ZL. A prepared international return must move from preparation to delivery mode to complete the real operational workflow."}
if __name__=="__main__":
    with ThreadPoolExecutor(2) as ex:list(ex.map(study.generate,[(p,n) for n in (1,2) for p in study.spec]))
