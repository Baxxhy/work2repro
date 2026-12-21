"""Resume from recorded replies. Ignore trailing junk after the first complete JSON object."""
import json,sys
from pathlib import Path
import plan,model

def first_object(*args):
    try:return model.ask(*args)
    except json.JSONDecodeError:
        folder,n=args[:2]
        s=plan.read(folder/f'{n}.json')['answer']
        data,end=json.JSONDecoder(strict=False).raw_decode(s)
        print('decoded',folder,n,'trailing characters',len(s)-end,flush=True)
        return data

if __name__=='__main__':
    plan.ask=first_object
    db=plan.read('.cache/input.json')
    if len(sys.argv)>1:db={k:db[k] for k in sys.argv[1:]}
    plan.main(db,5)
