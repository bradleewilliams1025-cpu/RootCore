from services import request


def send(v,text):
    request('https://graph.facebook.com/v23.0/'+v['Phone ID']+'/messages',
            {'Authorization':'Bearer '+v['Token'],'Content-Type':'application/json'},
            dict(messaging_product='whatsapp',to=v['Destination'],type='text',text=dict(body=text)),timeout=8)


def poll(v):
    return []

