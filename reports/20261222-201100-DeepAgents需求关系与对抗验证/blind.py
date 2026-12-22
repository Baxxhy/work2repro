"""Independent contract extraction. No filesystem tools or generated tests."""
import sys,os,json,hashlib,re,concurrent.futures as cf
from pathlib import Path
sys.path.insert(0,'deepagents_base')
from model import chat,read,save
from langchain_core.messages import HumanMessage
law="""You receive only a requirement and public entry signatures. Return plain Python source, not tests, no markdown. A runnable local relation between inputs and observable behavior is needed. Pick one important falsifiable obligation, not trivial type checks. No repository tools here. Provide:
quote = "a short exact continuous excerpt from the requirement"
from package.module import actual_function as subject  # or bind subject = Class.method (unbound). Use public imports.
def points():
    # yield label, args tuple, kwargs dict, one independently derived expected answer
    # use valid actual objects including receiver if needed. No calls to subject for expected answers.
    ...
def verdict(args, kwargs, answer):
    # Return True for an answer explicitly allowed at THESE inputs by the quoted requirement, False only if expressly forbidden, None if unknown.
    ...
Optionally define alternatives(args,kwargs,answer) yielding other valid answers where explicitly permitted. Use concrete Python return objects or exception instances. Design small contrasting examples where changing one important input must change the answer, keep an observable property unchanged, or gives a known result via a definition, small enumeration or boundary. Prefer realistic edge combinations over random strings. Derive verdict independently of execution; do not use subject, its actual result or tests as oracle. Work for unseen inputs where justified. If behavior is about mutated state or identity, check that directly in verdict and avoid claiming freely swappable answers. For complex cases use a partial verdict and explain missing observation. If no defensible rule, abstain with a brief comment."""
def task(k):
 p=Path('.laws',k)
 if (p/'record.json').exists():return
 d=read('.private/input.json')[k]
 req=d['text']
 prompt=law+'\nPublic API:\n'+'\n'.join(d['entries']+d['signatures'])+'\nRequirement:\n'+req
 try:
  m=chat(p).invoke([HumanMessage(content=prompt)])
  text=m.content.strip()
  if text.startswith('```'):text=text.partition('\n')[2].rsplit('```',1)[0]
  (p/'law.py').write_text(text)
  compile(text,'law.py','exec')
  save(p/'record.json',dict(ok=True,sha=hashlib.sha256(text.encode()).hexdigest()))
 except Exception as ex:
  save(p/'record.json',dict(ok=False,error=type(ex).__name__))
 print(k,read(p/'record.json')['ok'],flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(4) as pool:list(pool.map(task,sys.argv[1:] or Path('sample.txt').read_text().split()))

