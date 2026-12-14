from services import request


def call(v,path,body=None):
    data=request('https://slack.com/api/'+path,{'Authorization':'Bearer '+v['Token'],
                 'Content-Type':'application/json'},body,timeout=8)
    if not data['ok']:
        raise ValueError()
    return data


def send(v,text):
    call(v,'chat.postMessage',dict(channel=v['Channel'],text=text))


def poll(v):
    for msg in reversed(call(v,'conversations.history?channel='+v['Channel'])['messages']):
        if not msg.get('bot_id'):
            yield msg['ts'],msg.get('user'),msg.get('text','')

