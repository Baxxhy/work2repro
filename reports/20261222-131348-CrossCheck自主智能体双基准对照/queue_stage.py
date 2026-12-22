from confront import *
import time
with cf.ThreadPoolExecutor(18) as executor:
    todo=[(*j,b) for j in jobs() for b in [0,1]]
    pending=[]
    while todo:
        for item in todo.copy():
            k,d,b=item
            if Path('.runs',k,str(d),'draft.json').exists():
                todo.remove(item)
                pending.append(executor.submit(finish,item))
        for f in pending.copy():
            if f.done():
                try:f.result()
                except Exception:traceback.print_exc()
                pending.remove(f)
        if todo:time.sleep(4)
    for f in cf.as_completed(pending):
        try:f.result()
        except Exception:traceback.print_exc()
