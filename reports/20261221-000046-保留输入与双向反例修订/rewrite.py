from align import *
task="""Second stage. Apply minimal changes justified by the supplied requirement and audit. Return only a JSON array of edits [[first_line,last_line,"replacement Python source including indentation, no line numbers"], ...]. Each replaces an inclusive nonoverlapping range in the ORIGINAL numbered code. Use [] if no defensible edit. Never replace whole functions. Preserve the input space including values, decorators, default omissions, call arguments, order, generator and number of tests. Do not change build_cases or target. You may adjust API access paths if demonstrably wrong. Change actual assert/raises predicates, add discriminating checks, or fix observation protocol. Never add skips/xfails, suppress failures, catch additional exceptions, add imports, change environment, change setup or change test inputs. Avoid replacing a meaningful oracle by type/true/no crash. Treat audit as fallible; if concrete counterexamples are present they apply only under the modeled preconditions and types; verify against the original text first. Output no commentary."""
def prepare(k):
 r=db[k];folder=P('.calls')/k
 v=load(folder/'audit.json')['answer']
 c=solveall(k,r,v);dump(folder/'alignment.json',c)
 return c
def do(t):
 k,method=t;r=db[k];folder=P('.calls')/k
 is_struct=method!='Self';d=body(k,r,is_struct)
 d['audit']=load(folder/('audit.json' if is_struct else 'review.json'))['answer']
 if method=='Formal':d['counterexamples']=load(folder/'alignment.json')['feedback']
 return call(k,method,task,d)
if __name__=='__main__':
 calls=[]
 for k,r in db.items():
  if ('__' in k)!=(sys.argv[1]=='SG'):continue
  c=prepare(k);print(k,len(c['feedback']),flush=True)
  calls.extend((k,m) for m in ['Self','Checklist']+(['Formal'] if c['feedback'] else []))
 with cf.ThreadPoolExecutor(5) as ex:list(ex.map(do,calls))
