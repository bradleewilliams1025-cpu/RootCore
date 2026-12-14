import base64
import json
import urllib.request
import urllib.parse
from services import NoRedirect


def call(v,body=None):
    token=base64.b64encode((v['SID']+':'+v['Token']).encode()).decode()
    url='https://api.twilio.com/2010-04-01/Accounts/'+v['SID']+'/Messages.json'
    req=urllib.request.Request(url,urllib.parse.urlencode(body).encode() if body else None,
                               {'Authorization':'Basic '+token})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=8) as resp:
        return json.load(resp)


def send(v,text):
    call(v,dict(From=v['From'],To=v['Destination'],Body=text))


def poll(v):
    for m in reversed(call(v)['messages']):
        if m['direction']=='inbound' and m['from']==v['Destination'] and m['to']==v['From']:
            yield m['sid'],m['from'],m['body']

