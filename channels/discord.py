from services import request


def call(v,body=None):
    return request('https://discord.com/api/v10/channels/'+v['Channel']+'/messages',
                   {'Authorization':'Bot '+v['Token'],'Content-Type':'application/json'},body,timeout=8)


def send(v,text):
    call(v,dict(content=text,allowed_mentions=dict(parse=[])))


def poll(v):
    for msg in reversed(call(v)):
        if not msg['author'].get('bot'):
            yield msg['id'],msg['author']['id'],msg['content']

