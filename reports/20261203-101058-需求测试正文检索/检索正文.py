import json,re,requests,concurrent.futures as cf,subprocess,hashlib
from pathlib import Path
p=Path('/tmp/seabstracts')
ft=p/'fulltexts';ft.mkdir(exist_ok=True)
d=Path(__file__).resolve().parent
rows=json.loads((p/'ACL.json').read_text())
sel=[r for r in rows if re.search(r'software (?:development|engineering|testing|requirements)|code generat|coding agent|test suite|unit tests?|competitive programming|test case generation|program synthesis|repository.level|programming problems',r[3],re.I)]
def go(r):
 k,t,u,a=r
 try:
  ret=requests.get(u.rstrip('/')+'.pdf',timeout=25);ret.raise_for_status()
  if ret.content[:4]!=b'%PDF':raise ValueError('non-PDF')
  h=hashlib.sha256(ret.content).hexdigest();text=subprocess.run(['pdftotext','-layout','-','-'],input=ret.content,capture_output=True,timeout=30).stdout.decode(errors='replace');(ft/u.split('/')[-2]).write_text(text)
  body=re.sub(r'\s+',' ',re.split(r'\n\s*(?:References|Bibliography)\s*\n',text)[0])
  match=re.search(r'generat(?:ing|e[ds]?|ion of) (?:[\w-]+ ){0,6}(?:test cases?|unit tests?|test suites?|test scripts?)|(?:test cases?|unit tests?|test suites?) (?:are |were )?generated|test (?:case |suite )?generation|acceptance tests?',body,re.I)
  return (k,t,u,len(text),h,match.group() if match else '')
 except Exception as e:return(k,t,u,0,'',str(e)[:100])
with cf.ThreadPoolExecutor(12) as ex:res=list(ex.map(go,sel))
(d/'正文覆盖-12-03.json').write_text(json.dumps(res,ensure_ascii=False));print('ACL PDFs',len(res),sum(bool(x[3]) for x in res),flush=True)
