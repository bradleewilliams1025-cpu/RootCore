from services import request


def send(v,text):
    if not v['Relay URL'].startswith('https://'):
        raise ValueError()
    request(v['Relay URL'],{'Authorization':'Bearer '+v['Relay key'],'Content-Type':'application/json'},
            dict(conversation=v['Destination'],text=text),timeout=8)


def poll(v):
    return []

