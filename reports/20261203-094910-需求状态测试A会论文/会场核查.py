import requests,concurrent.futures,json,subprocess
from pathlib import Path
from lxml import html
d=Path(__file__).resolve().parent
def go(k):
 slug=k.lower()+'-2026';end={'ICSE':'research-track','FSE':'research-papers','ISSTA':'research-papers','ASE':'research-track'}[k];u=f'https://conf.researchr.org/track/{slug}/{slug}-{end}'
 b=Path('/tmp/issta26-html').read_bytes() if k=='ISSTA' and Path('/tmp/issta26-html').exists() else subprocess.run(['curl','-sL','--max-time','55',u],capture_output=True).stdout
 if not b:return []
 out=[]
 for tr in html.fromstring(b).xpath('//tr[.//strong/a[@data-event-modal]]'):
  a=tr.xpath('.//strong/a[@data-event-modal]')[0];track=' '.join(tr.xpath('.//*[@class="prog-track"]//text()')).strip()
  t=' '.join(a.text_content().split()).replace('Distinguished Paper Award','').strip();out.append([k,track,t,u])
 return out
with concurrent.futures.ThreadPoolExecutor() as ex:rows=[x for r in ex.map(go,['ICSE','FSE','ASE','ISSTA']) for x in r]
(d/'会场题录-12-03.json').write_text(json.dumps(rows,ensure_ascii=False))
from collections import Counter
print(Counter((k,track) for k,track,t,u in rows).most_common(30))
