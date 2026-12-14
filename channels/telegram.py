from services import request


def call(v,method,data):
    return request('https://api.telegram.org/bot'+v['Token']+'/'+method,body=data,timeout=8)['result']


def send(v,text):
    call(v,'sendMessage',dict(chat_id=v['Chat'],text=text))


def poll(v):
    for item in call(v,'getUpdates',dict(timeout=0,allowed_updates=['message'])):
        msg=item.get('message',{})
        chat=msg.get('chat',{})
        if chat.get('type')=='private' and str(chat['id'])==v['Chat'] and 'text' in msg:
            yield item['update_id'],str(msg['from']['id']),msg['text']
        call(v,'getUpdates',dict(offset=item['update_id']+1,limit=1,timeout=0))

