"""RootCore v0.3 · loopback gateway and single durable RootWorks worker."""
import json
import os
import sqlite3
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

import builder as b
import services as s

import base64
import hmac
import growth as gr
import runtime
import channels
import operations
import toolshed

G = sys.modules[__name__]
IO = threading.RLock()
SERVER = WORKER = None
TOKEN = os.getenv('ROOTCORE_TOKEN','')
HOST, PORT = os.getenv('ROOTCORE_HOST','127.0.0.1'), int(os.getenv('ROOTCORE_PORT', '8800'))
VERSION = s.load_version()
DB = s.DATA / 'rootcore.db'
WAKE = threading.Event()
LOCK = threading.RLock()
TEAM = b.roster()
LIVE = {}
FOUND = {}


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


class Connection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def db():
    c = sqlite3.connect(DB, timeout=30, factory=Connection)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, root TEXT, kind TEXT, input TEXT, status TEXT,
            created TEXT, started TEXT, finished TEXT, result TEXT, model TEXT, tries INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, root TEXT, who TEXT, text TEXT, ts TEXT, job INTEGER);
        CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, root TEXT, text TEXT, ts TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts TEXT, what TEXT);
        CREATE TABLE IF NOT EXISTS draft_counts(brand TEXT PRIMARY KEY, total INTEGER);
        CREATE TABLE IF NOT EXISTS timers(root TEXT PRIMARY KEY, due REAL);
        CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY, action TEXT, detail TEXT, status TEXT, created TEXT);
        """)
        gr.init(c)
        if 'due' not in [r[1] for r in c.execute('PRAGMA table_info(jobs)')]:
            c.execute('ALTER TABLE jobs ADD COLUMN due REAL DEFAULT 0')
        c.execute("UPDATE jobs SET status='queued' WHERE status='running'")
        c.execute("INSERT INTO audit(ts,what) VALUES(?,?)", (now(), 'gateway start '+VERSION))


def enqueue(c, root, kind, task):
    jid = c.execute("INSERT INTO jobs(root,kind,input,status,created) VALUES(?,?,?,'queued',?)",
                    (root, kind, task, now())).lastrowid
    if kind == 'ask':
        c.execute("INSERT INTO messages(root,who,text,ts,job) VALUES(?,'owner',?,?,?)",
                  (root, task, now(), jid))
    return jid


def quiet(cfg, clock):
    start, end = cfg.get('quiet', ['00:00']*2)
    return start <= clock < end if start <= end else clock >= start or clock < end


def claim():
    with LOCK, db() as c:
        cfg = s.load(b.SCHEDULES, {})
        t = time.time()
        active = cfg.get('minutes') and not quiet(cfg, now()[11:16])
        if active:
            for task in cfg['jobs']:
                root = task['root']
                due = c.execute('SELECT due FROM timers WHERE root=?', (root,)).fetchone()
                if due and due[0] > t:
                    continue
                if not c.execute("SELECT 1 FROM jobs WHERE root=? AND status IN ('queued','running')", (root,)).fetchone():
                    enqueue(c, root, 'scheduled', task['task'])
                c.execute('INSERT OR REPLACE INTO timers VALUES(?,?)', (root, t+60*cfg['minutes']))
        job = c.execute("""SELECT * FROM jobs WHERE status='queued' AND due<=?
                        AND (kind!='scheduled' OR ?) ORDER BY kind='scheduled',id LIMIT 1""",
                        (t, bool(active))).fetchone()
        if job:
            c.execute("UPDATE jobs SET status='running', started=?, tries=tries+1 WHERE id=?", (now(), job['id']))
            role=TEAM.get(job['root'], b.ROOTS.get(job['root']))
            if role is None:
                c.execute("UPDATE jobs SET status='cancelled',finished=? WHERE id=?",(now(),job['id']))
                return None
            return job, role, s.load(b.PROFILE, {})


def perform(job, role, profile):
    root, jid = job['root'], job['id']
    def say(state):
        LIVE[root] = dict(state=state, word=role['words'][state], since=time.time(), job=jid)
    say('loading')
    try:
        say('reading')
        result,model=runtime.turn(G,job,role,profile,say)
        limit=next((x['auto'] for x in profile.get('units',[]) if x['name']==role.get('unit')),0)
        say('working')
        with db() as c:
            lesson=gr.reflect(c,job,root,result,True,limit)
            c.execute("INSERT INTO traces(job,agent,phase,detail) VALUES(?,?,'reflect',?)",(jid,root,lesson))
            c.execute("UPDATE jobs SET status='done', finished=?, result=?, model=? WHERE id=?", (now(), result, model, jid))
            if job['kind'] == 'ask':
                c.execute("INSERT INTO messages(root,who,text,ts,job) VALUES(?,?,?,?,?)",
                          (root, root, result+'\n\n— answered with '+model, now(), jid))
            elif job['kind'] == 'scheduled':
                state = 'pending'
                if role.get('unit'):
                    brand = role['unit']
                    limit = next((x['auto'] for x in profile['units'] if x['name']==brand), 0)
                    c.execute("""INSERT INTO draft_counts VALUES(?,1)
                              ON CONFLICT(brand) DO UPDATE SET total=total+1""", (brand,))
                    n = c.execute('SELECT total FROM draft_counts WHERE brand=?', (brand,)).fetchone()[0]
                    if n*limit//100 > (n-1)*limit//100:
                        state = 'auto-approved draft'
                draft=c.execute("INSERT INTO approvals(action,detail,status,created) VALUES('draft',?,?,?)",
                          (role['name']+' · '+result, state, now()))
                c.execute('INSERT INTO links VALUES(?,?)',(draft.lastrowid,jid))
        say('done')
    except Exception:
        retry = job['tries'] < 2
        with db() as c:
            c.execute('UPDATE jobs SET status=?, due=?, finished=?, result=? WHERE id=?',
                      ('queued' if retry else 'failed', time.time()+10*2**job['tries'],
                       None if retry else now(), 'No answer. Check brain settings.', jid))
            if not retry:
                gr.reflect(c,job,root,'Failed',False)
            if not retry and job['kind']=='ask':
                c.execute("INSERT INTO messages(root,who,text,ts,job) VALUES(?,?,?,?,?)",
                          (root, root, 'No answer after three tries. Check brain settings.', now(), jid))
        say('waiting' if retry else 'idle')


def worker():
    while True:
        with IO:
            with db() as c:
                gr.compact(c)
            work = claim()
            if work:
                perform(*work)
        if work:
            # Let pending schedule controls and backups take IO between jobs.
            time.sleep(.01)
        else:
            WAKE.wait(2)
            WAKE.clear()


def card(k, r):
    live = LIVE.get(k, {})
    age = int(time.time()-live.get('since', time.time()))
    if not live or (live['state'] in ('done', 'waiting') and age > 6):
        live = dict(state='idle', word=r['words']['idle'], job=None)
    return {**r, **live, 'for': age}


def status():
    with LOCK, db() as c:
        def count(sql):
            return c.execute('SELECT COUNT(*) FROM '+sql).fetchone()[0]
        profile = s.load(b.PROFILE, {})
        return dict(version=VERSION, time=now(), queue=count("jobs WHERE status IN ('queued','running')"),
                    jobs_done=count("jobs WHERE status='done'"), memory=count('messages')+count('notes'),
                    pending=count("approvals WHERE status='pending'"), profile=profile,
                    roots={k: card(k,r) for k,r in b.ROOTS.items() if not TEAM or k in TEAM},
                    team=[card(k,r) for k,r in TEAM.items()],
                    models=dict(local=dict(up=any(k in FOUND for k in s.LOCAL)),
                                chatgpt=dict(connected='ChatGPT' in FOUND)))


def detect():
    global FOUND
    FOUND = {} if '--test' in sys.argv else s.detect()
    return FOUND


def address(text):
    text=text.strip()[:2000]
    if text.startswith('@'):
        for key,r in sorted(TEAM.items(),key=lambda x:-len(x[1]['name'])):
            tag='@'+r['name']+' '
            if text.casefold().startswith(tag.casefold()):
                return key,text[len(tag):]
        raise ValueError()
    return 'titan',text


def start_worker():
    global WORKER
    WORKER=threading.Thread(target=worker,daemon=True)
    WORKER.start()


def decide_team(c, row, approve):
    global TEAM
    if type(approve) is not bool:
        raise ValueError()
    key, _, description = row['detail'].partition(' · ')
    job = c.execute('SELECT job FROM links WHERE approval=?',(row['id'],)).fetchone()[0]
    with LOCK:
        if approve:
            p = s.load(b.PROFILE)
            if key in TEAM or runtime.department(key) != description:
                raise ValueError()
            p.setdefault('departments', []).append(key)
            TEAM = b.build(b.clean(p,True),keep_draft=True)
            if b.DRAFT.exists():
                draft = s.load(b.DRAFT)
                draft['profile'].setdefault('departments', []).append(key)
                s.save(b.DRAFT,draft)
        state = 'approved' if approve else 'rejected'
        note = ('Added ' if approve else 'Declined ') + description
        c.execute('UPDATE approvals SET status=? WHERE id=?',(state,row['id']))
        c.execute('UPDATE rings SET review=?,reflection=? WHERE job=?',(1 if approve else -1,note,job))
        c.execute("INSERT INTO messages(root,who,text,ts,job) VALUES('titan','titan',?,?,?)",(note,now(),job))
    return {}


def post(path, data):
    global TEAM
    if path=='fields':
        import setupflow
        return setupflow.fields(data['profile'],data['step'],FOUND)
    if path == 'detect':
        return detect()
    if path in ('grow','workers'):
        with IO, LOCK, db() as c:
            p = s.load(b.PROFILE,dict(company='My company',demo=False,channels={'web':{'enabled':True}}))
            if b.DRAFT.exists() and path=='grow':
                raise ValueError('Finish saved setup first.')
            if path=='grow':
                p.update(full=True,simple=False)
            else:
                if not p.get('full') or type(data['enabled']) is not bool:
                    raise ValueError()
                keys = set(data['workers'])
                if not keys or not keys <= b.WORKERS:
                    raise ValueError()
                active = set(p.get('active_workers',[]))
                p['active_workers'] = sorted(active | keys if data['enabled'] else active - keys)
                c.execute("DELETE FROM timers WHERE root IN ("+','.join('?' for _ in keys)+")",tuple(keys))
                if not data['enabled']:
                    c.executemany("UPDATE jobs SET status='cancelled' WHERE kind='scheduled' AND status='queued' AND root=?",[(k,) for k in keys])
            p = b.clean(p,True)
            TEAM = b.build(p,keep_draft=True)
            if b.DRAFT.exists():
                draft=s.load(b.DRAFT)
                draft['profile']['active_workers']=p['active_workers']
                s.save(b.DRAFT,draft)
            WAKE.set()
            return dict(departments=sum(r.get('kind')=='department' for r in TEAM.values()),
                        workers=len(b.WORKERS), enabled=len(p['active_workers']))
    if path == 'simple':
        with LOCK, db() as c:
            if b.PROFILE.exists() or b.DRAFT.exists():
                raise ValueError()
            brain = data['main']
            goal = data['goal'].strip()
            if not goal or (brain and brain not in FOUND):
                raise ValueError()
            enabled = [brain] + [k for k in FOUND if k in s.LOCAL and k != brain] if brain else []
            p = b.clean(dict(simple=True, owner=data['owner'], company='My workspace',
                             goal=goal, main=brain, enabled=enabled, scanned=True, demo=False,
                             channels={'web': {'enabled': True}}), True)
            TEAM = b.build(p)
            jid = enqueue(c,'titan','ask',goal)
            WAKE.set()
            return dict(job=jid)
    if path == 'test':
        with LOCK:
            values = s.secrets().get(data['name'], {})
        result='Failed'
        try:
            result=s.connector(data['name'], values)
            return dict(message=result)
        finally:
            with db() as c:
                if any(x['name']==data['name'] for x in s.CAT):
                    c.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',('connector/'+data['name'],result+' · '+now()))
    if path == 'decision':
        with db() as c:
            row = c.execute("SELECT * FROM approvals WHERE id=? AND status='pending'", (data['id'],)).fetchone()
            if row and row['action']=='team':
                with IO:
                    pending = c.execute("SELECT * FROM approvals WHERE id=? AND status='pending'",(row['id'],)).fetchone()
                    if not pending:
                        raise ValueError()
                    result = decide_team(c,pending,data['approve'])
                    c.commit()
                    return result
            state = 'approved' if data['approve'] else 'rejected'
            if type(data['approve']) is not bool:
                raise ValueError()
            if not row or not c.execute("UPDATE approvals SET status=? WHERE id=? AND status='pending'",
                                       (state, row['id'])).rowcount:
                raise ValueError()
        with db() as c:
            c.execute('UPDATE rings SET review=? WHERE job=(SELECT job FROM links WHERE approval=?)',
                      (1 if data['approve'] else -1,row['id']))
        if state=='approved' and row['action']=='tool':
            try:
                state=runtime.decision(G,row)
            except Exception:
                state='Tool unavailable'
            with db() as c:
                c.execute("UPDATE approvals SET status=? WHERE id=?",('Result · '+state,row['id']))
                c.execute("UPDATE rings SET metric=? WHERE job=(SELECT job FROM links WHERE approval=?)",
                          (-1 if state=='Tool unavailable' else 1,row['id']))
        if state == 'approved' and row['action']=='read':
            try:
                state = s.connector(row['detail'], s.secrets()[row['detail']], True)
            except Exception:
                state = 'Read failed'
            with db() as c:
                c.execute('UPDATE approvals SET status=? WHERE id=?', (state, row['id']))
        return {}
    if path in ('backup','restore'):
        with IO, LOCK: return operations.post(G,path,data)
    with LOCK, db() as c:
        if path in ('save', 'preview', 'build'):
            p = b.clean(data['profile'], path=='build')
            if path == 'save':
                s.save(b.DRAFT, dict(profile=p, step=max(0,min(8,int(data['step'])))))
            if path == 'build':
                first=not b.PROFILE.exists()
                TEAM = b.build(p)
                if first and p['demo']:
                    enqueue(c,'titan','ask',p['goal'] or 'Plan the first goal for '+p['company'])
                c.execute('DELETE FROM timers')
                c.execute("UPDATE jobs SET status='cancelled' WHERE kind='scheduled' AND status='queued'")
                LIVE.clear()
            return dict(team=list(b.plan(p).values()))
        if path == 'credentials':
            name = data['name']
            if name.startswith('channel.'):
                fields = b.Q['channels'][name[8:]][2:]+['Owners']
            else:
                fields = ['Key'] if name in s.CLOUD else next(x['fields'] for x in s.CAT if x['name']==name)
            vault = s.secrets()
            if data.get('clear'):
                vault.pop(name, None)
            else:
                for k in fields:
                    val = data['values'].get(k, '').strip()
                    if val:
                        vault.setdefault(name, {})[k] = val
            try:
                s.save(s.VAULT, vault)
            except OSError:
                raise ValueError('Secure storage unavailable. No credentials saved.') from None
            return dict(saved={k:list(v) for k,v in vault.items()})
        if path in ('ask', 'check'):
            task = 'Worker check' if path=='check' else data['text'].strip()[:2000]
            if not task:
                raise ValueError()
            agent,task=address(task)
            jid = enqueue(c, agent, 'test' if path=='check' else 'ask', task)
            c.commit()
            WAKE.set()
            return dict(job=jid)
        if path == 'draft':
            action, detail = data['action'], data['detail'].strip()[:4000]
            if not detail or action not in ('posting','spending','emailing','deleting','read','draft'):
                raise ValueError()
            if action=='read' and not any(x['name']==detail and x['read'] for x in s.CAT):
                raise ValueError()
            c.execute("INSERT INTO approvals(action,detail,status,created) VALUES(?,?,'pending',?)",
                      (action,detail,now()))
            return {}
    with LOCK:
        return operations.post(G,path,data)


def get(path):
    if path == '/health':
        return dict(ok=True)
    if path == '/api/status':
        return status()
    if path == '/api/setup':
        with LOCK:
            return dict(fresh=not b.PROFILE.exists() and not b.DRAFT.exists(), **s.load(b.DRAFT, dict(profile=s.load(b.PROFILE, {}), step=0)),
                        questions=b.Q,catalog=s.CAT, types=b.TYPES, platforms=b.PLATFORMS,
                        schedules=list(b.INTERVAL), local=list(s.LOCAL), cloud=list(s.CLOUD),
                        ram=s.ram(), saved={k:list(v) for k,v in s.secrets().items()})
    with db() as c:
        if path == '/api/messages':
            return [dict(r) for r in c.execute('SELECT id,root,who,text,ts,job FROM messages ORDER BY id DESC LIMIT 40')][::-1]
        if path == '/api/jobs':
            return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 100')]
        if path == '/api/approvals':
            return [dict(r) for r in c.execute("SELECT * FROM approvals ORDER BY status='pending' DESC,id DESC")]
        if path.startswith('/api/'):
            return operations.get(G,c,path[5:])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, obj, mime='application/json'):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        host=self.headers.get('Host')
        if host not in (f'{HOST}:{PORT}',f'localhost:{PORT}',f'127.0.0.1:{PORT}',os.getenv('ROOTCORE_PUBLIC_HOST','')) or not host:
            return False
        if not TOKEN:
            return True
        auth=self.headers.get('Authorization','')
        basic=base64.b64encode(('owner:'+TOKEN).encode()).decode()
        return hmac.compare_digest(auth,'Bearer '+TOKEN) or hmac.compare_digest(auth,'Basic '+basic)

    def do_GET(self):
        if not self.valid():
            self.send_response(401)
            self.send_header('WWW-Authenticate','Basic realm="RootCore"')
            self.end_headers()
            return
        path = self.path.split('?')[0]
        if path in ('/', '/index.html') and not b.PROFILE.exists():
            self.send_response(302)
            self.send_header('Location', '/setup')
            self.end_headers()
            return
        if path in {f'/assets/roots/{k}.jpg' for k in b.ROOTS}:
            return self.send(200,(s.BASE/path[1:]).read_bytes(),'image/jpeg')
        if path in {'/assets/growth/'+k+'.svg' for k in ('growth-cycle','growth-cycle-animated','seed-to-forest','growth-rings','root-system')}:
            return self.send(200,(s.BASE/path[1:]).read_bytes(),'image/svg+xml')
        if path in ('/manifest.webmanifest','/sw.js'):
            return self.send(200,(s.BASE/'web'/path[1:]).read_bytes(),'text/javascript' if path.endswith('.js') else 'application/manifest+json')
        if path in ('/', '/setup', '/index.html', '/tree.jpg', '/roots.js'):
            name = path[1:] if path in ('/tree.jpg','/roots.js') else 'index.html'
            mime = {'tree.jpg':'image/jpeg','roots.js':'text/javascript','index.html':'text/html; charset=utf-8'}
            asset={'index.html':'trunk.html','roots.js':'trunk.js'}.get(name,name)
            return self.send(200, (s.BASE/'web'/asset).read_bytes(), mime[name])
        try:
            with LOCK:
                result = get(path)
        except Exception:
            return self.send(500, dict(error='Cannot read local data.'))
        self.send(404 if result is None else 200, result)

    def do_POST(self):
        if not self.valid() or self.headers.get('X-RootCore')!='1' or not self.path.startswith('/api/'):
            return self.send(403, {})
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 256000:
                raise ValueError()
            data=json.loads(self.rfile.read(size))
            if self.path in ('/api/relay/teams','/api/relay/whatsapp'):
                name=self.path.split('/')[-1]
                v=s.secrets()['channel.'+name]
                rule=s.load(b.PROFILE)['channels'][name]
                if not rule['enabled'] or not v.get('Relay key') or not hmac.compare_digest(v['Relay key'],self.headers.get('X-Relay','')):
                    raise ValueError()
                channels.inbound(G,name,rule,v,(data['id'],data['sender'],data['text']))
                result={}
            else:
                if self.path in ('/api/simple','/api/build','/api/decision','/api/promote'):
                    with IO:
                        result=post(self.path[5:],data)
                else:
                    result = post(self.path[5:],data)
        except Exception as e:
            message = 'Check your fields, credentials and connection.'
            if self.path=='/api/credentials' and str(e)=='Secure storage unavailable. No credentials saved.':
                message = str(e)
            if self.path=='/api/build' and type(e) is ValueError and str(e).startswith(('Choose ','Enable ','Add ')):
                message = str(e)
            return self.send(400, dict(error=message))
        self.send(200, result)


def migrate_profiles():
    global TEAM
    for path in (b.DRAFT,b.PROFILE):
        raw=s.load(path,{})
        old=raw.get('profile',raw)
        if 'brands' in old:
            migrated=b.clean(old)
            if path==b.PROFILE:
                TEAM=b.build(migrated,keep_draft=True)
                with db() as c:
                    for table in ('jobs','messages','timers'):
                        c.execute(f"UPDATE OR IGNORE {table} SET root=replace(root,'brand-','unit-') WHERE root LIKE 'brand-%'")
            else:
                s.save(path,dict(profile=migrated,step=raw.get('step',0)+int(raw.get('step',0)>=4)))


def boot():
    global SERVER, TEAM
    if HOST!='127.0.0.1' and len(TOKEN)<24:
        raise ValueError('Set a long ROOTCORE_TOKEN before remote use')
    SERVER = server = ThreadingHTTPServer((HOST, PORT), Handler)
    init_db()
    if any('brands' in obj.get('profile',obj) for obj in (s.load(b.DRAFT,{}),s.load(b.PROFILE,{}))):
        operations.snapshot(G)
    migrate_profiles()
    if sys.stdout:
        import splash
        sys.stdout.reconfigure(encoding='utf-8')
        st = status()
        print(splash.ansi(dict(addr=f'{HOST}:{PORT}', phone='local only', phone_ok=False,
                               models=st['profile'].get('main') or 'Local discovery',
                               memory=f"RootMind · {st['memory']} notes", queue=f"RootWorks · {st['queue']} waiting",
                               awake={k.upper() for k in (TEAM or ['titan'])})))
    start_worker()
    for channel in b.Q['channels']:
        if channel not in ('web','pwa'):
            threading.Thread(target=channels.loop,args=(G,channel),daemon=True).start()
    if '--test' not in sys.argv:
        threading.Thread(target=detect, daemon=True).start()
        if not b.PROFILE.exists() and '--no-browser' not in sys.argv:
            url = f'http://{HOST}:{PORT}/setup'
            if os.name == 'nt':
                os.startfile(url)
            else:
                threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    server.serve_forever()


if __name__ == '__main__':
    try:
        boot()
    except KeyboardInterrupt:
        pass



