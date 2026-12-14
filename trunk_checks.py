"""Extra Trunk integration scenarios. Never use a real provider or a live vault."""
import json
import os
import subprocess
import tempfile
import sys
import time
from unittest.mock import patch
import urllib.request

import builder as b
import gateway as g
import growth as gr
import services as s
import toolshed
import channels


def wait(api,jid):
    for _ in range(100):
        job=next(x for x in api('jobs') if x['id']==jid)
        if job['status']=='done':
            return job
        time.sleep(.1)
    raise AssertionError(job['status'])


def integration(api,folder):
    assert api('doctor')['scheduler']
    assert api('setup')['questions']['steps'][4].startswith('How do')
    assert len(api('fields',step=4,profile={}))>=22
    for shape,(kind,_) in b.Q['shapes'].items():
        p=dict(company='Example',shape=shape,units=[dict(name='Unit')])
        assert b.clean(p)['units'][0]['type']==kind
        assert any(x['role']=='Unit lead' for x in api('preview',profile=p)['team'])
    assert b.clean(dict(brands=[dict(name='One')]))['units'][0]['type']=='brand'
    assert api('status')['profile']['units'][0]['type']=='brand'
    demo=next(j for j in api('jobs') if j['kind']=='ask')
    wait(api,demo['id'])
    assert any(x['phase']=='return' for x in api('trace'))
    job=wait(api,api('ask',text='@Oak plan launch')['job'])
    assert job['root']=='oak'
    assert any(x['phase']=='reflect' for x in api('trace'))
    before=api('growth')['recipes']
    api('rate',job=job['id'],rating=1)
    assert before!=api('growth')['recipes']
    item=api('skills')['proposed'][0]
    api('promote',name=item['name'])
    assert api('skills')['week']>=1
    assert any(x['name']==item['name'] for x in api('skills')['installed'])
    api('memory',agent='shared',text='Remember greenhouse')
    memo=api('memory')[0]
    api('memory',id=memo['id'],agent='shared',text='Edited greenhouse')
    assert api('memory')[0]['text']=='Edited greenhouse'
    grant=api('permissions')['agents'][0]
    grant['tools']+=['write','code','calendar','calendar_add','shell','mcp']
    api('grant',**grant)
    job=wait(api,api('ask',text='/tool write {"name":"test.txt","text":"Hello"}')['job'])
    assert 'approval' in job['result']
    dest=folder/'data/workspace/test.txt'
    assert not dest.exists()
    api('decision',id=api('approvals')[0]['id'],approve=True)
    assert dest.read_text()=='Hello'
    assert api('audit')
    backup=api('backup',run=True)['name']
    api('memory',agent='shared',text='After snapshot')
    api('restore',name=backup)
    assert not any(x['text']=='After snapshot' for x in api('memory'))
    assert dest.read_text()=='Hello'
    for command in (['status'],['doctor'],['skills','list'],['ask','Plan the launch']):
        result=subprocess.run([sys.executable,'-S','rootcore.py',*command],cwd=folder,
                env=dict(os.environ,ROOTCORE_PORT='8899',ROOTCORE_HOST='127.0.0.1',ROOTCORE_TOKEN=''),capture_output=True,timeout=20,creationflags=s.FLAGS)
        assert result.returncode==0,result.stderr[:80]
    print('Units, shared fields, first goal, traces, ratings, skills, memory, tools, restore and CLI OK')


def standalone(folder):
    with patch.object(g,'DB',folder/'growth.db'),patch.object(toolshed,'SPACE',folder/'space'),patch.object(s,'DATA',folder):
        g.init_db()
        with g.db() as c:
            for k in range(1,41):
                gr.plant(c,k,'oak',dict(growth=True),'Plan a launch')
                assert c.execute('SELECT sum(seed) FROM recipes JOIN run_recipe ON recipe=id').fetchone()[0]<=k*.3
            assert any(x['pruned'] for x in gr.lineage(c))
            assert any(',' in x['parents'] for x in gr.lineage(c))
            gr.remember(c,'oak','greenhouse')
            assert gr.recall(c,'oak','greenhouse') and not gr.recall(c,'forge','greenhouse')
            for _ in range(6):
                c.execute("INSERT INTO recall VALUES('shared','greenhouse','2020-01-01')")
            gr.compact(c)
            assert c.execute("SELECT count(*) FROM recall WHERE day='2020-01-01'").fetchone()[0]==1
            try:
                toolshed.reserve(c,dict(agent='oak',rate=1,tokens=10,spend=0),1,True)
                raise AssertionError()
            except PermissionError:
                pass
        assert gr.matches('Plan a launch')
        assert not gr.matches('zzzqqq')
        for name in ['../bad.txt','D:bad.txt','bad.py']:
            try:
                toolshed.file(name)
                raise AssertionError()
            except ValueError:
                pass
        assert toolshed.local('code',dict(expression='2+2')).strip()=='4'
        assert toolshed.local('shell',dict(command='pwd')).strip()=='workspace'
        assert 'Review' in toolshed.local('calendar_add',dict(title='Review',at='2026-12-16'))
        assert 'Review' in toolshed.local('calendar',{})
        assert toolshed.local('email_draft',dict(text='Hi'))=='Hi'
        with patch.object(s,'secrets',return_value={'Brave Search':{'Key':'test'}}),patch.object(s,'request',return_value={'web':{'results':['ok']}}):
            assert 'ok' in toolshed.execute('search',{'query':'plan'})
        with patch.object(g,'TEAM',b.plan(b.clean(dict(company='Test')))):
            v=dict(Owners='42',Chat='42')
            rule=dict(agents='Titan,Oak',enabled=True)
            channels.inbound(g,'telegram',rule,v,(1,'7','secret'))
            assert not g.get('/api/jobs')
            for _ in range(2):
                channels.inbound(g,'telegram',rule,v,(2,'42','@Oak plan today'))
            assert len(g.get('/api/jobs'))==1
            assert g.get('/api/jobs')[0]['root']=='oak'
            with g.db() as c:
                c.execute("UPDATE jobs SET status='done',result='Hello'")
            with patch.object(s,'secrets',return_value={'channel.telegram':v}),patch('channels.telegram.poll',return_value=[]),patch('channels.telegram.send') as send:
                channels.cycle(g,'telegram',rule)
                assert send.call_count==1
            for name in b.Q['channels']:
                if name not in ('web','pwa'):
                    assert callable(channels.adapter(name).poll) and callable(channels.adapter(name).send)
    print('Recipe limits, pruning, grafting, FTS isolation, budgets, local tools and channel routing OK')


def transport_tests(folder):
    from unittest.mock import MagicMock
    import io
    import secrets
    import urllib.error
    import rootcore
    values=dict(Chat='42',Owners='42',Token=secrets.token_hex(12))
    telegram=channels.adapter('telegram')
    update={'update_id':17,'message':{'text':'hello','chat':{'type':'private','id':42},'from':{'id':42}}}
    with patch.object(telegram,'call',side_effect=[[update],[]]):
        assert list(telegram.poll(values))==[(17,'42','hello')]
    with patch.object(telegram,'call') as call:
        telegram.send(values,'Titan hello')
        assert call.call_args.args[1]=='sendMessage'
    with patch.object(g,'DB',folder/'channels.db'),patch.object(g,'TEAM',b.plan(b.clean({}))):
        g.init_db()
        rule=dict(agents='Titan',enabled=True)
        with g.db() as c:
            c.execute("INSERT INTO routes VALUES(1,'telegram','42',1)")
            c.execute("INSERT INTO approvals VALUES(1,'draft','Review','pending','Today')")
            c.execute("INSERT INTO links VALUES(1,1)")
        channels.inbound(g,'telegram',rule,values,(25,'42','approve 1'))
        assert g.get('/api/approvals')[0]['status']=='approved'
        channels.inbound(g,'telegram',dict(rule,quiet=['00:00','23:59']),values,(26,'42','hello'))
        if g.now()[11:16]!='23:59':
            assert not g.get('/api/jobs')
    with patch.object(toolshed,'smtplib') as smtp, patch.object(s,'secrets',return_value={
         'Gmail/SMTP':{'Host':'example.invalid','Port':'465','Email':'demo' + '@' + 'example.invalid','App password':values['Token']}}):
        toolshed.execute('email_send',dict(to='owner' + '@' + 'example.invalid',subject='test',text='Body'))
        assert smtp.SMTP_SSL.return_value.__enter__.return_value.send_message.called
    with patch('socket.getaddrinfo',return_value=[(0,0,0,0,('8.8.8.8',443))]), patch('urllib.request.build_opener') as client:
        response=client.return_value.open.return_value.__enter__.return_value
        response.read.return_value=b'<rss><title>Demo feed</title></rss>'
        for name in ('fetch','rss'):
            assert 'Demo feed' in toolshed.execute(name,dict(url='https://example.invalid'))
        response.read.return_value=b'{"result":{"tools":[]}}'
        response.headers.get.return_value=None
        assert 'tools' in toolshed.mcp({'Command or URL':'https://example.invalid'}, {})
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        root=s.BASE.__class__(temp)
        script=root/'skills/demo/scripts/measure.expr'
        script.parent.mkdir(parents=True)
        script.write_text('21*2',encoding='utf8')
        with patch.object(s,'BASE',root),patch.object(toolshed,'SPACE',root/'work'):
            assert toolshed.execute('skill_script',dict(skill='demo',script='measure.expr')).strip()=='42'
    (folder/'mcp').mkdir()
    (folder/'mcp/demo.py').write_text("""import json,sys
for line in sys.stdin:
    msg=json.loads(line)
    if 'id' in msg:
        print(json.dumps(dict(id=msg['id'],result=msg['method'])),flush=True)
""",encoding='utf8')
    with patch.object(s,'BASE',folder):
        assert 'tools/call' in toolshed.mcp({'Command or URL':'demo.py'},{'name':'test'})
    with patch.object(rootcore,'start',return_value={'version':'0.3'}),patch.object(rootcore,'choice',return_value='Terminal'),patch.object(rootcore,'api') as rpc,patch('builtins.print'):
        rpc.side_effect=[dict(questions=b.Q,profile={},step=8),dict(team=[]),[]]
        with patch.object(rootcore,'choice',side_effect=['Terminal','Pause']):
            rootcore.setup()
    print('Telegram transport, remote approval, email, fetch, RSS, MCP stdio/HTTP and terminal OK')


def token_test(folder):
    import secrets
    token=secrets.token_hex(20)
    # Boot a genuine old profile and a separate in-progress draft.
    legacy=dict(company='Legacy example',types=['Shop'],brands=[dict(name='Storefront')])
    s.save(folder/'data/profile.json',legacy)
    s.save(folder/'data/setup.json',dict(step=6,profile=dict(legacy,company='Pending change')))
    proc=subprocess.Popen([sys.executable,'-S','gateway.py','--test'],cwd=folder,
        env=dict(os.environ,ROOTCORE_PORT='8899',ROOTCORE_TOKEN=token,ROOTCORE_HOST='127.0.0.1'),
        creationflags=s.FLAGS,stdout=subprocess.DEVNULL)
    try:
        url='http://127.0.0.1:8899/api/'
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            try:
                client.open(url+'status',timeout=2)
                raise AssertionError('Missing authentication')
            except urllib.error.HTTPError as exc:
                assert exc.code==401
                break
            except OSError:
                time.sleep(.1)
        headers={'Authorization':'Bearer '+token}
        status=json.load(client.open(urllib.request.Request(url+'status',headers=headers)))
        assert status['profile']['units'][0]['type']=='brand'
        draft=json.load(client.open(urllib.request.Request(url+'setup',headers=headers)))
        assert draft['profile']['company']=='Pending change' and draft['step']==7
        assert any(x['name']=='Storefront' for x in draft['profile']['units'])
        assert any((folder/'backups').glob('*/profile.json'))
        try:
            client.open(urllib.request.Request(url+'stop',b'{}',headers))
            raise AssertionError('Missing CSRF check')
        except urllib.error.HTTPError as exc:
            assert exc.code==403
        subprocess.run([sys.executable,'-S','rootcore.py','stop'],env=dict(os.environ,ROOTCORE_PORT='8899',ROOTCORE_TOKEN=token,ROOTCORE_HOST='127.0.0.1'),
                       cwd=folder,timeout=8,creationflags=s.FLAGS,check=True,stdout=subprocess.DEVNULL)
        proc.wait(timeout=8)
        assert proc.returncode==0
        print('Token authentication, CSRF and CLI stop OK')
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()


