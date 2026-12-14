import json
import urllib.request
import uuid
from services import NoRedirect


def call(v,path,body=None):
    if not v['Homeserver'].startswith('https://'):
        raise ValueError()
    url=v['Homeserver'].rstrip('/')+'/_matrix/client/v3/rooms/'+v['Room']+'/'+path
    req=urllib.request.Request(url,json.dumps(body).encode() if body else None,
            {'Authorization':'Bearer '+v['Token'],'Content-Type':'application/json'},method='PUT' if body else 'GET')
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=8) as resp:
        return json.load(resp)


def send(v,text):
    call(v,'send/m.room.message/'+uuid.uuid4().hex,dict(msgtype='m.text',body=text))


def poll(v):
    for m in reversed(call(v,'messages?dir=b&limit=20')['chunk']):
        if m['sender']!=v['Bot ID'] and m['type']=='m.room.message':
            yield m['event_id'],m['sender'],m['content']['body']

