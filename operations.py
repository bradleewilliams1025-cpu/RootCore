import json
import time
import shutil
import sqlite3
import tempfile
import subprocess
import xml.etree.ElementTree as ET
import os
import re
from datetime import datetime
import services as s
import builder as b
import growth as gr
import toolshed as tools
import channels

BACKUPS=s.BASE/'backups'


def snapshot(g):
    BACKUPS.mkdir(exist_ok=True,mode=0o700)
    dest=BACKUPS/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest.mkdir(mode=0o700)
    for path in s.DATA.rglob('*'):
        if path.is_symlink() or not path.resolve().is_relative_to(s.DATA.resolve()):
            raise ValueError()
        target=dest/path.relative_to(s.DATA)
        if path.is_dir():
            target.mkdir(exist_ok=True)
        elif path!=g.DB and not path.name.startswith('rootcore.db-'):
            shutil.copy2(path,target)
    with g.db() as source:
        copy=sqlite3.connect(dest/g.DB.name)
        try:
            source.backup(copy)
        finally:
            copy.close()
    return dest.name


def restore(g,name):
    if not re.fullmatch(r'\d{8}-\d{6}-\d{6}',name):
        raise ValueError()
    source=BACKUPS/name
    if not (source/g.DB.name).is_file() or any(x.is_symlink() for x in source.rglob('*')):
        raise ValueError()
    before=snapshot(g)
    with tempfile.TemporaryDirectory(dir=s.BASE) as tmp:
        stage=s.BASE/tmp
        shutil.copytree(source,stage/'new')
        os.replace(s.DATA,stage/'old')
        try:
            os.replace(stage/'new',s.DATA)
            g.init_db()
            g.migrate_profiles()
            if b.PROFILE.exists():
                g.TEAM=b.build(b.clean(s.load(b.PROFILE)),keep_draft=True)
            else:
                g.TEAM={}
            g.LIVE.clear()
        except Exception:
            if s.DATA.exists():
                os.replace(s.DATA,stage/'failed')
            os.replace(stage/'old',s.DATA)
            raise
    return before


def task_health():
    if os.name!='nt':
        return 'No Windows task required'
    try:
        check=subprocess.run(['schtasks.exe','/Query','/TN','RootCore Gateway','/XML'],
                             timeout=4,creationflags=s.FLAGS,capture_output=True)
        if check.returncode:
            return 'Optional task missing or inaccessible'
        xml=ET.fromstring(check.stdout)
        commands=xml.findall('.//{*}Command')
        return ('Windowless' if commands and all((x.text or '').lower().endswith('pythonw.exe')
                 for x in commands) else 'Check launcher for visible windows')
    except (OSError,ET.ParseError,subprocess.TimeoutExpired):
        return 'Task check unavailable'


def doctor(g,c):
    stuck=c.execute("""SELECT count(*) FROM jobs WHERE status='running' AND
                     started<datetime('now','localtime','-15 minutes')""").fetchone()[0]
    try:
        vault=s.secrets()
    except OSError:
        vault={}
    try:
        s.protect(b'probe')
        vault_status='available'
    except OSError:
        vault_status='unavailable'
    script=s.BASE/'install-autostart.ps1'
    hidden=script.exists() and 'pythonw' in script.read_text(encoding='utf-8-sig') and (os.name!='nt' or bool(s.FLAGS))
    tests={r['key'][10:]:r['value'] for r in c.execute("SELECT * FROM meta WHERE key LIKE 'connector/%'")}
    metadata={name:tests.get(name,'untested') for name in vault}
    return dict(models=list(g.FOUND),connectors=metadata,storage=vault_status,
                diskMB=shutil.disk_usage(s.BASE).free//1048576,ramGB=s.ram(),
                scheduler=bool(g.WORKER and g.WORKER.is_alive()),stuck=stuck,
                hiddenLauncher=hidden,logonTask=task_health(),localVersion=s.load_version(),running=g.VERSION,
                backups=sorted([x.name for x in BACKUPS.glob('*') if x.is_dir()],reverse=True))


def get(g,c,key):
    if key=='doctor':
        return doctor(g,c)
    if key=='growth':
        return dict(recipes=gr.lineage(c),rings=[dict(r) for r in c.execute('SELECT * FROM rings ORDER BY job DESC LIMIT 100')])
    if key=='skills':
        return dict(installed=gr.catalog(),proposed=gr.catalog(gr.PENDING),
                    week=c.execute('SELECT count(*) FROM rings WHERE kept AND created>?',(time.time()-604800,)).fetchone()[0])
    if key=='permissions':
        return dict(registry=tools.REGISTRY,agents=[tools.policy(c,k,v) for k,v in g.TEAM.items()],
                    usage=[dict(x) for x in c.execute("SELECT agent,sum(tokens) tokens,sum(spend) spend FROM usage WHERE day=date('now') GROUP BY agent")])
    sql={'memory':'SELECT rowid AS id,* FROM recall ORDER BY rowid DESC',
         'trace':'SELECT * FROM traces ORDER BY id DESC LIMIT 120',
         'audit':'SELECT * FROM audit ORDER BY id DESC LIMIT 200'}
    if key in sql:
        return [dict(x) for x in c.execute(sql[key])]


def post(g,key,d):
    if key=='backup':
        return dict(name=snapshot(g))
    if key=='restore':
        return dict(previous=restore(g,d['name']))
    if key=='hello':
        name=d['channel']
        if name not in ('web','pwa'):
            v=s.secrets()['channel.'+name]
            if not d.get('approve') or not v['Owners'].strip():
                raise ValueError()
            channels.adapter(name).send(v,'Titan · Hello from RootCore!')
        return dict(message='Titan · Hello from RootCore!')
    with g.db() as c:
        if key=='memory':
            if d.get('id'):
                c.execute('DELETE FROM recall WHERE rowid=?',(d['id'],))
            if d.get('text'):
                if d['agent'] not in [*g.TEAM,'shared']:
                    raise ValueError()
                gr.remember(c,d['agent'],d['text'])
        elif key=='grant':
            if d['agent'] not in g.TEAM or not set(d['tools'])<=tools.REGISTRY.keys():
                raise ValueError()
            c.execute('INSERT OR REPLACE INTO grants VALUES(?,?,?,?,?)',
                      (d['agent'],json.dumps(d['tools']),max(0,int(d['tokens'])),max(0,float(d['spend'])),max(0,float(d['rate']))))
        elif key=='promote':
            gr.promote(c,d['name'])
        elif key=='rate':
            if d['rating'] not in (-1,1):
                raise ValueError()
            c.execute('UPDATE rings SET rating=? WHERE job=?',(d['rating'],d['job']))
        elif key=='repair':
            if not g.WORKER or not g.WORKER.is_alive():
                c.execute("UPDATE jobs SET status='queued' WHERE status='running'")
                c.commit()
                g.start_worker()
            g.WAKE.set()
        elif key=='stop':
            import threading
            threading.Thread(target=g.SERVER.shutdown,daemon=True).start()
        else:
            raise ValueError()
    return {}

