"""Use an empty, ephemeral model channel. No built-in or dynamic tools registered."""
from pathlib import Path
import json,subprocess,tempfile,os
def turn(p,instruction,payload,schema):
    with tempfile.TemporaryDirectory() as td,(p/'stderr').open('w') as err,(p/'rpc.log').open('w') as log:
        proc=subprocess.Popen(['codex','app-server','-c','model_catalog_json='+json.dumps(str(Path(os.environ['LUNA_CATALOG']).resolve())),'-c','model_reasoning_effort="medium"'],cwd=td,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True)
        def send(method,params,i=None):
            proc.stdin.write(json.dumps(dict(method=method,params=params,**({} if i is None else dict(id=i))))+'\n');proc.stdin.flush()
        def messages():
            for line in proc.stdout:
                x=json.loads(line)
                if 'error' in x:raise RuntimeError(str(x['error'])[:500])
                if x.get('method') and 'id' in x:raise RuntimeError('unexpected server tool request')
                yield x
            raise RuntimeError('connection closed')
        def result(i):
            for x in messages():
                if x.get('id')==i:return x['result']
        try:
            send('initialize',dict(clientInfo=dict(name='deepagents_base',version='1.0'),capabilities={'experimentalApi':True}),1)
            result(1);send('initialized',{})
            send('thread/start',dict(ephemeral=True,environments=[],isolatedDynamicTools=True,dynamicTools=[],model='gpt-6-luna',baseInstructions=instruction,developerInstructions='Return exactly the requested response object.'),2)
            r=result(2)
            auth={k:r.get(k) for k in ('model','reasoningEffort')}
            print(json.dumps(auth),file=log,flush=True)
            assert r['model']=='gpt-6-luna' and r.get('reasoningEffort')=='medium',auth
            send('turn/start',dict(threadId=r['thread']['id'],model='gpt-6-luna',effort='medium',input=[dict(type='text',text=payload)],outputSchema=schema),3)
            final='';usage=None;out=[]
            for x in messages():
                m=x.get('method');y=x.get('params',{})
                if m=='thread/tokenUsage/updated':usage=y['tokenUsage']['last']
                if m=='item/completed':
                    item=y['item'];kind=item['type']
                    print(kind,file=log,flush=True)
                    if kind=='agentMessage':
                        final=item['text'];out.append(dict(type='item.completed',item=dict(type='agent_message',id=item.get('id'),phase=item.get('phase'),text=final)))
                    elif kind not in ('userMessage','reasoning'):raise RuntimeError(kind)
                if m=='turn/completed':
                    if y['turn']['status']!='completed':raise RuntimeError(str(y['turn'].get('error'))[:340])
                    break
            if not out or not usage:raise RuntimeError('missing reply or usage')
            out.append(dict(type='turn.completed',usage=dict(input_tokens=usage['inputTokens'],output_tokens=usage['outputTokens'],cached_input_tokens=usage['cachedInputTokens'],reasoning_output_tokens=usage.get('reasoningOutputTokens'))))
            return out
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
