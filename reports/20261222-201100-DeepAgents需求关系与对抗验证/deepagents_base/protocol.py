import json
def parse(events,tools):
    batches=[];seen={};done=False
    for event in events:
        if done:raise ValueError('after completion')
        if event['type']=='turn.completed':
            done=True;continue
        item=event['item']
        if item.get('type')!='agent_message':raise ValueError('unknown event')
        key=item.get('id')
        if key and key in seen:
            if item!=seen[key]:raise ValueError('conflicting replay')
            continue
        if key:seen[key]=item
        d=json.loads(item['text'])
        if set(d)!={'text','tool_calls'} or not isinstance(d['text'],str) or not isinstance(d['tool_calls'],list):raise ValueError('schema')
        for c in d['tool_calls']:
            if set(c)!={'name','arguments'} or c['name'] not in tools or not isinstance(c['arguments'],dict):raise ValueError('tool schema')
        if not d['text'].strip() and not d['tool_calls']:raise ValueError('empty')
        batches.append(d)
    if not done or not batches:raise ValueError('incomplete')
    actions=[c for d in batches for c in d['tool_calls']]
    if len(batches)>1 and not all(d['tool_calls'] for d in batches):raise ValueError('ambiguous termination')
    if len(batches)>1 and len({json.dumps(d,sort_keys=True) for d in batches})!=len(batches):raise ValueError('ambiguous replay')
    return dict(text='\n'.join(d['text'] for d in batches),tool_calls=actions)
def checkhistory(history):
    outstanding=set();ids=set()
    for m in history:
        if m['role']=='tool':
            if m['tool_call_id'] not in outstanding:raise ValueError('orphan result')
            outstanding.remove(m['tool_call_id'])
        else:
            if outstanding:raise ValueError('missing result')
            for c in m['calls']:
                if not c['id'] or c['id'] in ids:raise ValueError('duplicate id')
                ids.add(c['id']);outstanding.add(c['id'])
    if outstanding:raise ValueError('dangling id')
