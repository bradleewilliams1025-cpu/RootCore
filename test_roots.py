"""Isolated integration test. Optional --screenshots uses an existing Chrome browser."""
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from unittest.mock import patch

import trunk_checks
import gateway as g
import services as s

URL = 'http://127.0.0.1:8899'
client = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(path, **data):
    req = urllib.request.Request(URL+'/api/'+path, json.dumps(data).encode() if data else None,
                                 {'X-RootCore':'1'})
    with client.open(req, timeout=40) as r:
        return json.load(r)


def screenshot(folder, title, path):
    if '--screenshots' not in sys.argv:
        return
    edge = Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
    dest = s.BASE/'screenshots'
    dest.mkdir(exist_ok=True)
    subprocess.run([edge, '--headless=new','--disable-crashpad-for-testing','--disable-breakpad', '--disable-gpu', '--disable-background-networking',
                    '--no-first-run', '--disable-sync', '--user-data-dir='+str(folder/'edge'),
                    '--virtual-time-budget=3200','--window-size=1280,960',
                    '--screenshot='+str(dest/(title+'.png')), path if path.startswith('file:') else URL+path],
                    creationflags=s.FLAGS, timeout=35, check=True)
    assert (dest/(title+'.png')).exists()


def full_checks(folder):
    profile=api('status')['profile']
    preview=api('preview',profile=dict(profile,full=True))['team']
    assert len(preview)==148
    assert api('grow',full=True)==dict(departments=24,workers=120,enabled=0)
    state=api('status')
    assert state['profile']['goal']==profile['goal'] and not state['profile']['simple']
    workers=[r for r in state['team'] if r.get('kind')=='worker']
    leads=[r for r in state['team'] if r.get('kind')=='department']
    assert len(set(x['name'] for x in workers))==120
    assert all(not x['enabled'] and all(x[k] for k in ('words','skills','tools','schedule','model','role')) for x in workers)
    for root in ('oak','titan','forge','sage'):
        assert sum(x['root']==root for x in leads)==6
    assert all(sum(x['parent']==lead['id'] for x in workers)==5 for lead in leads)
    assert not s.load(folder/'data/schedules.json')['jobs']
    person=workers[0]
    reply=trunk_checks.wait(api,api('ask',text='@'+person['name']+' Research a launch')['job'])
    assert reply['root']==person['id'] and 'Offline' in reply['model']
    assert not api('status')['profile']['active_workers']
    try:
        api('workers',workers=['titan'],enabled=True)
        raise AssertionError('Executive accepted as worker')
    except urllib.error.HTTPError as e:
        assert e.code==400
    assert api('workers',workers=[person['id']],enabled=True)['enabled']==1
    assert len(s.load(folder/'data/schedules.json')['jobs'])==1
    assert api('workers',workers=[person['id']],enabled=False)['enabled']==0
    assert not s.load(folder/'data/schedules.json')['jobs']
    for asset in ['roots/titan.jpg','growth/growth-cycle.svg','growth/root-system.svg']:
        with client.open(URL+'/assets/'+asset) as response:
            assert response.headers['Content-Type'].startswith('image/')
    print('Full company, dormant roster, on-demand work, activation and assets OK')


def simple_checks(folder):
    env=dict(os.environ,ROOTCORE_PORT='8899',ROOTCORE_HOST='127.0.0.1',ROOTCORE_TOKEN='')
    started=time.monotonic()
    for restart in (False, True):
        proc=subprocess.Popen([sys.executable,'-S','gateway.py','--test'],cwd=folder,env=env,
                              creationflags=s.FLAGS,stdout=subprocess.DEVNULL)
        try:
            for _ in range(60):
                time.sleep(.1)
                assert proc.poll() is None
                try:
                    state=api('setup')
                    break
                except OSError:
                    continue
            assert state['fresh'] != restart
            if restart:
                assert [r['id'] for r in api('status')['team']]==['titan','store','store-worker']
                full_checks(folder)
                continue
            jid=api('simple',owner='',goal='Plan a weekend market',main='')['job']
            assert 'Offline' in trunk_checks.wait(api,jid)['model']
            assert time.monotonic()-started<60
            for approve in (False,True):
                assert list(api('status')['roots'])==['titan']
                jid=api('ask',text='I need someone for my shop')['job']
                assert 'Merchandiser' in trunk_checks.wait(api,jid)['result']
                assert len(api('status')['team'])==1
                row=api('approvals')[0]
                assert row['action']=='team'
                api('decision',id=row['id'],approve=approve)
                ring=api('growth')['rings'][0]
                assert ring['job']==jid and ring['review']==(1 if approve else -1)
                assert ('Added' if approve else 'Declined') in ring['reflection']
            assert trunk_checks.wait(api,api('ask',text='@Store Plan a launch')['job'])['root']=='store'
        finally:
            proc.terminate()
            proc.wait()
    print('Simple setup, chat, hiring decisions, rings and restart OK')


def run(folder):
    for filename in ['builder.py','services.py','gateway.py','splash.py','rootcore.py','setupflow.py','runtime.py','growth.py','toolshed.py','operations.py','questions.json','VERSION','install-autostart.ps1']:
        shutil.copy(s.BASE/filename,folder)
    for name in ['web','seedbank','connectors','channels','skills','assets']:
        shutil.copytree(s.BASE/name,folder/name)
    (folder/'roots').mkdir()
    for name in ['roots.json','titan.md']:
        shutil.copy(s.BASE/'roots'/name,folder/'roots')
    with tempfile.TemporaryDirectory(dir=s.BASE) as solo:
        shutil.copytree(folder,solo,dirs_exist_ok=True)
        simple_checks(Path(solo))
    for second in (False, True):
        proc = subprocess.Popen([sys.executable,'-S','gateway.py','--test'], cwd=folder,
            env=dict(os.environ, ROOTCORE_PORT='8899',ROOTCORE_HOST='127.0.0.1',ROOTCORE_TOKEN=''), creationflags=s.FLAGS, stdout=subprocess.DEVNULL)
        try:
            for _ in range(50):
                time.sleep(.1)
                assert proc.poll() is None
                try:
                    api('status')
                    break
                except OSError:
                    pass
            if second:
                assert api('status')['profile']==profile
                assert api('status')['team'][4]['name']=='Cedar 1'
                assert api('jobs')[0]['status']=='done'
                assert bool(api('setup')['saved'])==vault_ok
                print('Restart OK')
                continue
            assert client.open(URL).geturl()==URL+'/setup'
            screenshot(folder,'welcome','/setup')
            if '--screenshots' in sys.argv:
                import splash
                page=folder/'splash.html'
                page.write_text('<meta charset="utf-8"><body style="background:#080a09"><pre style="font:20px/1.05 Consolas;padding:42px">'+splash.as_html()+'</pre>',encoding='utf8')
                screenshot(folder,'splash',page.as_uri())
            key=secrets.token_hex(24)
            vault_ok=True
            try:
                s.protect(b'probe')
            except OSError:
                vault_ok=False
                print('DPAPI unavailable. Testing fail-closed behaviour.')
            try:
                api('credentials',name='OpenAI',values={'Key':key})
                assert vault_ok
            except urllib.error.HTTPError as e:
                assert not vault_ok and e.code==400
                assert not (folder/'data/credentials.bin').exists()
            assert key not in str(api('setup'))
            if vault_ok and os.name=='nt':
                assert key.encode() not in (folder/'data/credentials.bin').read_bytes()
            p=dict(company='Evergreen Studio',owner='Alex',types=['Personal'],brands=[])
            small=api('preview',profile=p)['team']
            p.update(types=['Content','Shop'],brands=[dict(name='Wildwood',posts=2,auto=45)])
            api('save',profile=p,step=7)
            assert api('setup')['step']==7
            screenshot(folder,'team','/setup')
            assert len(api('build',profile=p)['team'])>len(small)
            profile=api('status')['profile']
            assert profile['units'][0]['auto']==30
            api('draft',action='spending',detail='Test')
            api('decision',id=api('approvals')[0]['id'],approve=False)
            assert api('approvals')[0]['status']=='rejected'
            api('check',run=True)
            for _ in range(50):
                time.sleep(.1)
                if api('jobs')[0]['status']=='done':
                    break
            assert api('jobs')[0]['model']=='offline'
            screenshot(folder,'home','/')
            trunk_checks.integration(api,folder)

            print('First run, team, approvals, silent check OK')
        finally:
            proc.terminate()
            proc.wait()


def scheduler(folder):
    cfg = folder/'test.json'
    s.save(cfg, dict(minutes=60,quiet=['00:00']*2,jobs=[dict(root='oak',task='Plan')]))
    with patch.object(g,'DB',folder/'test.db'), patch.object(g.b,'SCHEDULES',cfg), patch.object(g.b,'PROFILE',folder/'empty'):
        g.init_db()
        job=g.claim()
        assert job[0]['kind']=='scheduled'
        g.init_db()
        with patch.object(s,'route',side_effect=RuntimeError()):
            g.perform(*g.claim())
        assert not g.claim()
        with g.db() as c:
            assert c.execute('SELECT due FROM jobs').fetchone()[0]>time.time()
            c.execute('UPDATE jobs SET due=0')
        with patch.object(s,'route',return_value=('Draft','test')):
            g.perform(*g.claim())
        assert not g.claim()
        assert g.get('/api/approvals')[0]['status']=='pending'
        print('Scheduling, crash recovery, retry backoff and draft OK')


def connectors(folder):
    token = secrets.token_hex(24)
    with patch.object(g, 'DB',folder/'review.db'), patch.object(s,'request',return_value={'id':1}) as request, patch.object(s,'secrets',return_value={'GitHub':{'Token':token}}):
        g.init_db()
        g.post('draft',dict(action='read',detail='GitHub'))
        request.assert_not_called()
        g.post('decision',dict(id=1,approve=True))
        assert request.call_count==1
        assert token not in str(g.get('/api/approvals'))
        assert 'Read succeeded' in g.get('/api/approvals')[0]['status']
        request.reset_mock()
        s.connector('n8n webhook',{'Webhook URL':'https://example.invalid/'+token})
        assert token not in str(request.call_args)
        assert request.call_args.kwargs['head']
        print('Read approval and webhook isolation OK')


if __name__=='__main__':
    import release
    for sample in [b'abc'+b'@'+b'example.org', b'X'*40, b'sk-'+b'K'*16, b'password'+b'='+bytes([34])+b'x'*12+bytes([34])]:
        try:
            release.scan({'sample':sample})
        except ValueError:
            continue
        raise AssertionError('Secret sample passed the release gate')
    with patch.object(s,'ram',return_value=16):
        assert list(s.rank_brains({'ChatGPT':'Codex','Local':'model-2b','Ollama':'model-8b'}))==['Ollama','Local','ChatGPT']
    import rootcore
    with patch.object(rootcore,'start',return_value={'version':'0.3.0-alpha'}), patch.object(rootcore,'open_page') as page, patch.object(rootcore,'api') as rpc, patch('builtins.print'), patch('builtins.input',side_effect=['','','','Plan a launch','']):
        rpc.side_effect=[{'fresh':True},{'Ollama':'test'}, {'job':1}]
        rootcore.setup()
        rpc.assert_called_with('simple',owner='',goal='Plan a launch',main='Ollama')
        page.assert_called_once_with('/')
    assert g.quiet({'quiet':['22:00','06:00']},'01:00')
    assert not g.quiet({'quiet':['22:00','06:00']},'06:00')
    with patch.object(s,'answer',side_effect=[RuntimeError(),('ok','test')]):
        assert 'fallback' in s.route(dict(main='ChatGPT',backup='Ollama'),'','')[1]
    with tempfile.TemporaryDirectory(dir=s.BASE) as temp:
        trunk_checks.standalone(Path(temp))
        connectors(Path(temp))
        with patch.object(g.gr,'SKILLS',Path(temp)), patch.object(g.gr,'PENDING',Path(temp)/'proposals'), patch.object(g.toolshed,'SPACE',Path(temp)/'workspace'), patch.object(s,'DATA',Path(temp)):
            scheduler(Path(temp))
        trunk_checks.transport_tests(Path(temp))
        run(Path(temp))
        trunk_checks.token_test(Path(temp))




