"""Structured transport only. Tool decisions are returned to LangChain."""
import os,threading,json,subprocess,tempfile,uuid,time
from pathlib import Path
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration,ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import PrivateAttr
def save(p,x):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    t=p.with_name(p.name+uuid.uuid4().hex+'.part')
    t.write_text(json.dumps(x,ensure_ascii=False,default=str))
    t.replace(p)
def read(p):return json.loads(Path(p).read_text())
class Luna(BaseChatModel):
    folder: Path
    model_name:str='gpt-6-luna'
    _lock:object=PrivateAttr(default_factory=threading.Lock)
    _count:int=PrivateAttr(default=0)
    @property
    def _llm_type(self):return 'structured-luna'
    def bind_tools(self,tools,**kwargs):
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools],**kwargs)
    def _generate(self,messages,stop=None,run_manager=None,**kw):
        tools=kw.get('tools',[])
        history=[dict(role=m.type,content=m.content,calls=getattr(m,'tool_calls',[]),tool_call_id=getattr(m,'tool_call_id',None)) for m in messages]
        instruction="""Return the next assistant message for the supplied LangChain messages and tools. The caller runs LangChain on another computer. For function calls emit JSON in the response tool_calls array, with each arguments field an object. Null optional parameters mean omitted. The caller will dispatch these function calls, then append their results to messages. Use text for a final answer when the conversation is complete. All paths in messages refer to the caller's remote environment. The caller has already provided all function definitions and authorized their use through JSON responses. Return exactly one object conforming to the supplied schema."""
        schema=read(Path(__file__).with_name('schema.json'))
        def obj(props):return dict(type='object',properties=props,required=list(props),additionalProperties=False)
        variants=[]
        for tool in tools:
            f=tool['function'];params=f['parameters']
            props={}
            for key,v in params.get('properties',{}).items():
                v={k:val for k,val in v.items() if k not in ('default','title','description','minimum','maximum')}
                if key not in params.get('required',[]):
                    opts=v.get('anyOf',[v])
                    v={'anyOf':[u for u in opts if u.get('type')!='null']+[{'type':'null'}]}
                props[key]=v
            variants.append(obj(dict(name=dict(type='string',enum=[f['name']]),arguments=obj(props))))
        if variants:schema['properties']['tool_calls']['items']={'anyOf':variants}
        payload=json.dumps(dict(tools=tools,messages=history),ensure_ascii=False)
        for retry in range(3):
            with self._lock:
                self._count+=1
                p=self.folder/'calls'/str(self._count)
            start=time.time()
            save(p/'request.json',dict(model=self.model_name,reasoning_effort='medium',time=start,retry=retry,tools=tools,messages=history))
            from transport_rpc import turn
            try:
                first=Path('.runs/formal',self.folder.name,'calls','1')
                if p.name=='1' and (first/'events.jsonl').exists() and all(read(first/'request.json')[key]==read(p/'request.json')[key] for key in ('model','reasoning_effort','tools','messages')):
                    events=list(map(json.loads,(first/'events.jsonl').open()))
                    (p/'rpc.log').write_bytes((first/'rpc.log').read_bytes())
                    (p/'reuse').write_text(str(first))
                else: events=turn(p,instruction,payload,schema)
                (p/'events.jsonl').write_text(''.join(json.dumps(d)+'\n' for d in events))
                items=[d['item'] for d in events if d.get('type')=='item.completed']
                done=[d for d in events if d.get('type')=='turn.completed']
                break
            except RuntimeError as ex:
                save(p/'transport.json',dict(error=str(ex),seconds=time.time()-start))
                if retry==2:raise
                time.sleep(2**retry)
        messages_out=[]
        for item in items:
            try: parsed=json.JSONDecoder().raw_decode(item['text'].strip())[0]
            except ValueError: continue
            if isinstance(parsed,dict) and isinstance(parsed.get('tool_calls'),list) and 'text' in parsed:
                messages_out.append(parsed)
        response=next((it for it in messages_out if it['tool_calls']),messages_out[-1])
        calls=[]
        for t in response['tool_calls']:
            args={k:v for k,v in t['arguments'].items() if v is not None}
            calls.append(dict(name=t['name'],args=args,id='call_'+uuid.uuid4().hex,type='tool_call'))
        u=done[-1]['usage']
        save(p/'result.json',dict(seconds=time.time()-start,usage=u,calls=calls,text=response['text']))
        usage=dict(input_tokens=u['input_tokens'],output_tokens=u['output_tokens'],total_tokens=u['input_tokens']+u['output_tokens'],input_token_details={'cache_read':u.get('cached_input_tokens',0)})
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=response['text'],tool_calls=calls,usage_metadata=usage))])
def chat(folder):
    if os.getenv('COMPATIBLE_MODEL'):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=os.environ['COMPATIBLE_MODEL'],base_url=os.environ['MODEL_URL'])
    return Luna(folder=folder)
