"""Capability checks and bounded tools. Never run model-provided shell strings."""
import ast
import json
import operator
import os
import re
import smtplib
import ssl
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.message import EmailMessage

import services as s

SPACE=s.DATA/'workspace'
LEVELS={'read':'read list calendar fetch rss search','draft':'draft email_draft spawn',
        'act':'write email_send calendar_add','dangerous':'shell code mcp skill_script'}
REGISTRY={x:k for k,v in LEVELS.items() for x in v.split()}
APPROVAL=set('fetch rss search email_send write calendar_add shell code mcp skill_script'.split())


def policy(c,agent,role):
    row=c.execute('SELECT * FROM grants WHERE agent=?',(agent,)).fetchone()
    if row:
        return dict(row,tools=json.loads(row['tools']))
    return dict(agent=agent,tools=role.get('tools',['read','list','draft','spawn']),tokens=50000,spend=0,rate=0)


def reserve(c,policy,tokens,paid=False):
    cost=tokens*policy['rate']/1000 if paid else 0
    used,spent=c.execute("""SELECT coalesce(sum(tokens),0),coalesce(sum(spend),0) FROM usage
                         WHERE agent=? AND day=date('now')""",(policy['agent'],)).fetchone()
    if used+tokens>policy['tokens'] or spent+cost>policy['spend'] or (paid and not cost):
        raise PermissionError()
    c.execute("INSERT INTO usage VALUES(?,date('now'),?,?)",(policy['agent'],tokens,cost))


def file(name):
    SPACE.mkdir(exist_ok=True)
    if SPACE.is_symlink() or SPACE.resolve().parent!=s.DATA.resolve():
        raise ValueError()
    if not re.fullmatch(r'[\w-]{1,80}\.(txt|md|csv|json|ics)',name):
        raise ValueError()
    path=SPACE/name
    if path.is_reserved() or path.is_symlink() or path.resolve().parent!=SPACE.resolve():
        raise ValueError()
    if path.exists() and (not path.is_file() or path.stat().st_nlink!=1):
        raise ValueError()
    return path


def calculate(node):
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
    if isinstance(node,ast.Constant) and type(node.value) in (int,float):
        return node.value
    if isinstance(node,ast.BinOp) and type(node.op) in ops:
        return ops[type(node.op)](calculate(node.left),calculate(node.right))
    raise ValueError()


def local(tool,args):
    SPACE.mkdir(exist_ok=True)
    if tool=='list':
        file('check.txt')
        return ', '.join(x.name for x in SPACE.iterdir())[:2000]
    if tool=='read':
        return file(args['name']).read_text(encoding='utf8')[:4000]
    if tool=='write':
        with file(args['name']).open('x',encoding='utf8') as out:
            out.write(args['text'][:20000])
        return 'Created '+args['name']
    if tool in ('draft','email_draft'):
        return args['text'][:4000]
    if tool in ('calendar','calendar_add'):
        path=file('calendar.json')
        items=s.load(path,[])
        if tool=='calendar_add':
            from datetime import datetime
            items.append(dict(at=datetime.fromisoformat(args['at']).isoformat(),title=args['title'][:200]))
            s.save(path,items)
        return json.dumps(items[-30:])
    if tool=='shell':
        commands={'ls':'import os;print(os.listdir()[:100])','pwd':'print("workspace")'}
        file('check.txt')
        return subprocess.run([sys.executable,'-IS','-c',commands[args['command']]],cwd=SPACE,
                              creationflags=s.FLAGS,timeout=4,capture_output=True,check=True).stdout.decode()
    if tool=='skill_script':
        folder,script=args['skill'],args['script']
        if not re.fullmatch('[a-zA-Z0-9_-]+',folder) or not re.fullmatch(r'[a-zA-Z0-9_-]+\.expr',script):
            raise ValueError()
        path=s.BASE/'skills'/folder/'scripts'/script
        if path.resolve()!=path or path.stat().st_size>200:
            raise ValueError()
        return local('code',{'expression':path.read_text(encoding='utf-8-sig')})
    if tool=='code':
        node=ast.parse(args['expression'][:200],mode='eval')
        value=calculate(node.body)
        with tempfile.TemporaryDirectory(dir=SPACE) as folder:
            return subprocess.run([sys.executable,'-IS','-c','print('+repr(value)+')'],cwd=folder,
                                  capture_output=True,check=True,timeout=4,creationflags=s.FLAGS).stdout.decode()
    raise ValueError()


def mcp(config,args):
    target=config['Command or URL']
    proc=None
    session={}
    http=target.startswith(('https://','http://127.0.0.1:'))
    if not http:
        # Only owner-configured Python servers within the dedicated directory.
        base=s.BASE/'mcp'
        if not re.fullmatch(r'[\w-]+\.py',target) or (base/target).resolve().parent!=base.resolve():
            raise ValueError()
        proc=subprocess.Popen([sys.executable,'-IS',str(base/target)],cwd=base,
              creationflags=s.FLAGS,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def rpc(i,method,params):
        msg=dict(jsonrpc='2.0',method=method,params=params)
        if i:
            msg['id']=i
        payload=json.dumps(msg).encode()
        if http:
            req=urllib.request.Request(target,payload,{'Content-Type':'application/json',
                       'Accept':'application/json, text/event-stream',**session})
            with urllib.request.build_opener(s.NoRedirect()).open(req,timeout=10) as r:
                if r.headers.get('Mcp-Session-Id'):
                    session['Mcp-Session-Id']=r.headers['Mcp-Session-Id']
                if not i:
                    return
                if r.headers.get_content_type()=='text/event-stream':
                    for line in r:
                        if line.startswith(b'data:'):
                            data=json.loads(line[5:])
                            if data.get('id')==i:
                                return data['result']
                    raise ValueError()
                return json.loads(r.read(500000))['result']
        proc.stdin.write(payload+b'\n')
        proc.stdin.flush()
        if i:
            for _ in range(20):
                response=json.loads(proc.stdout.readline(500000))
                if response.get('id')==i:
                    return response['result']
            raise ValueError()
    try:
        if proc:
            import threading
            timer=threading.Timer(15,proc.kill)
            timer.start()
        rpc(1,'initialize',dict(protocolVersion='2025-03-26',capabilities={},clientInfo=dict(name='RootCore',version='0.3')))
        rpc(None,'notifications/initialized',{})
        result=rpc(2,'tools/call',dict(name=args['name'],arguments=args.get('arguments',{}))) if args.get('name') else rpc(2,'tools/list',{})
        return json.dumps(result)[:4000]
    finally:
        if proc:
            timer.cancel()
            proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()


def execute(tool,args):
    if tool in ('rss','fetch'):
        url=args['url']
        parts=urllib.parse.urlsplit(url)
        if parts.scheme!='https' or parts.username or not parts.hostname:
            raise ValueError()
        import socket,ipaddress
        if any(not ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(parts.hostname,443)):
            raise ValueError()
        with urllib.request.build_opener(s.NoRedirect()).open(url,timeout=10) as r:
            raw=r.read(200000)
        if tool=='rss':
            if b'<!' + b'DOCTYPE' in raw.upper():
                raise ValueError()
            return '\n'.join(x.text or '' for x in ET.fromstring(raw).findall('.//{*}title'))[:4000]
        return raw.decode('utf8','replace')[:4000]
    if tool=='search':
        url='https://api.search.brave.com/res/v1/web/search?'+urllib.parse.urlencode(dict(q=args['query']))
        result=s.request(url,{'X-Subscription-Token':s.secrets()['Brave Search']['Key']})
        return json.dumps(result['web']['results'][:4])[:4000]
    if tool=='mcp':
        return mcp(s.secrets()['MCP server (stdio/http)'],args)
    if tool=='email_send':
        v=s.secrets()['Gmail/SMTP']
        msg=EmailMessage()
        msg['To'],msg['Subject'],msg['From']=args['to'],args['subject'],v['Email']
        msg.set_content(args['text'])
        with smtplib.SMTP_SSL(v['Host'],int(v['Port']),context=ssl.create_default_context(),timeout=12) as server:
            server.login(v['Email'],v['App password'])
            server.send_message(msg)
        return 'Sent'
    return local(tool,args)

