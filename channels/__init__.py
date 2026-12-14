"""Private owner channels. Each adapter yields (event id, sender id, text)."""
import importlib
import time
import services as s
import builder as b


def adapter(name):
    if name not in b.Q['channels'] or name in ('web','pwa'):
        raise ValueError()
    return importlib.import_module('channels.'+name)


def allowed(values,sender):
    return bool(sender and str(sender) in [x.strip() for x in values['Owners'].split(',')])


def inbound(g,name,rule,values,event):
    uid,sender,text=event
    if not allowed(values,sender) or g.quiet(rule,g.now()[11:16]):
        return
    with g.db() as c:
        if not c.execute('INSERT OR IGNORE INTO events VALUES(?,?)',(name,str(uid))).rowcount:
            return
        if not text.strip():
            return
        parts=text.lower().split()
        if len(parts)==2 and parts[0] in ('approve','reject') and parts[1].isdigit():
            if name=='email':
                return
            row=c.execute("""SELECT 1 FROM routes r JOIN links l ON r.job=l.job JOIN approvals a ON a.id=l.approval
                          WHERE l.approval=? AND r.channel=? AND r.sender=? AND length(a.detail)<400 AND r.delivered=1""",(int(parts[1]),name,str(sender))).fetchone()
            if row:
                c.commit()
                g.post('decision',dict(id=int(parts[1]),approve=parts[0]=='approve'))
            return
        try:
            agent,task=g.address(text)
        except ValueError:
            return
        if name=='email' and task.startswith('/tool '):
            return
        if g.TEAM[agent]['name'].casefold() not in [x.strip().casefold() for x in rule['agents'].split(',')]:
            return
        jid=g.enqueue(c,agent,'ask',task)
        c.execute('INSERT INTO routes(job,channel,sender) VALUES(?,?,?)',(jid,name,str(sender)))
    g.WAKE.set()


def cycle(g,name,rule):
    if not rule.get('enabled') or g.quiet(rule,g.now()[11:16]):
        return
    values=s.secrets().get('channel.'+name,{})
    if not values.get('Owners'):
        return
    mod=adapter(name)
    with g.db() as c:
        rows=c.execute("""SELECT j.*,r.sender FROM jobs j JOIN routes r ON j.id=r.job
            WHERE channel=? AND delivered=0 AND status IN ('done','failed')""",(name,)).fetchall()
        for row in rows:
            if not allowed(values,row['sender']) or row['root'] not in g.TEAM:
                continue
            agent=g.TEAM[row['root']]
            if agent['name'].casefold() not in [x.strip().casefold() for x in rule['agents'].split(',')]:
                continue
            reply=agent['name']+' · '+agent['words']['done']+'\n'+row['result'][:1200]
            for a in c.execute("""SELECT * FROM approvals a JOIN links l ON a.id=l.approval
                                WHERE l.job=? AND status='pending'""",(row['id'],)):
                if name!='email' and len(a['detail'])<400:
                    reply+=f"\n{a['detail']} · approve {a['id']} / reject {a['id']}"
            mod.send(values,reply[:1950])
            c.execute('UPDATE routes SET delivered=1 WHERE job=?',(row['id'],))
            c.commit()
    for event in mod.poll(values):
        inbound(g,name,rule,values,event)


def loop(g,name):
    while True:
        try:
            rule=s.load(b.PROFILE,{}).get('channels',{}).get(name,{})
            if rule.get('enabled'):
                with g.IO:
                    cycle(g,name,rule)
        except Exception:
            with g.db() as c:
                c.execute('INSERT INTO audit(ts,what) VALUES(?,?)',(g.now(),name+' adapter unavailable'))
        time.sleep(12)

