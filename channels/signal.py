from services import request


def rpc(v,method,**params):
    data=request('http://127.0.0.1:8080/api/v1/rpc',{'Content-Type':'application/json'},
                 dict(jsonrpc='2.0',method=method,params=dict(account=v['Account'],**params),id=1),timeout=8)
    return data['result']


def send(v,text):
    rpc(v,'send',recipient=[v['Destination']],message=text)


def poll(v):
    for item in rpc(v,'receive',timeout=1):
        msg=item['envelope']
        if 'dataMessage' in msg and msg.get('sourceNumber')==v['Destination']:
            yield msg['timestamp'],msg['sourceNumber'],msg['dataMessage']['message']

