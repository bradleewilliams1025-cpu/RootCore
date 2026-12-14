"""RootGrowth. Keep feedback, recipes and memory local."""
import json
import re
import hashlib
import random
import time
from datetime import date
from services import BASE

SKILLS = BASE/'skills'
PENDING = SKILLS/'_proposed'
STOP = set('a an and the of to for with from how what this that please your our you'.split())


def init(c):
    c.executescript("""
    CREATE VIRTUAL TABLE IF NOT EXISTS recall USING fts5(agent UNINDEXED, text, day UNINDEXED);
    CREATE TABLE IF NOT EXISTS rings(job INTEGER PRIMARY KEY,agent,recipe,success,rating DEFAULT 0,
        review DEFAULT 0,metric DEFAULT 0,reflection,skill,kept DEFAULT 0,created);
    CREATE TABLE IF NOT EXISTS recipes(id INTEGER PRIMARY KEY,agent,season,genes,parents,seed,pruned DEFAULT 0);
    CREATE TABLE IF NOT EXISTS traces(id INTEGER PRIMARY KEY,job,agent,phase,detail,created DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS run_recipe(job INTEGER PRIMARY KEY,recipe);
    CREATE TABLE IF NOT EXISTS grants(agent PRIMARY KEY,tools,tokens,spend,rate);
    CREATE TABLE IF NOT EXISTS usage(agent,day,tokens,spend);
    CREATE TABLE IF NOT EXISTS links(approval PRIMARY KEY,job);
    CREATE TABLE IF NOT EXISTS meta(key PRIMARY KEY,value);
    CREATE TABLE IF NOT EXISTS routes(job PRIMARY KEY,channel,sender,delivered DEFAULT 0);
    CREATE TABLE IF NOT EXISTS events(channel,uid,PRIMARY KEY(channel,uid));
    """)


def words(text):
    return set(re.findall(r'\w{3,}',text.lower()))-STOP


def remember(c, agent, text):
    c.execute('INSERT INTO recall VALUES(?,?,?)',(agent,text[:2000],date.today().isoformat()))


def recall(c, agent, task):
    query = ' OR '.join('"'+x+'"' for x in sorted(words(task))[:16])
    if not query:
        return ''
    rows = c.execute("""SELECT text FROM recall WHERE recall MATCH ? AND agent IN (?, 'shared')
                      ORDER BY rank LIMIT 4""",(query,agent))
    return '\n'.join(r[0] for r in rows)[:2000]


def compact(c):
    today = date.today().isoformat()
    if c.execute("SELECT 1 FROM meta WHERE key='night' AND value=?",(today,)).fetchone():
        return
    for agent,day in c.execute('SELECT agent,day FROM recall WHERE day<? GROUP BY agent,day HAVING count(*)>3',(today,)).fetchall():
        rows = c.execute('SELECT text FROM recall WHERE agent=? AND day=? ORDER BY rowid DESC LIMIT 12',(agent,day))
        summary = ' · '.join(dict.fromkeys(r[0][:150] for r in rows))
        c.execute('DELETE FROM recall WHERE agent=? AND day=?',(agent,day))
        c.execute('INSERT INTO recall VALUES(?,?,?)',(agent,summary,day))
    c.execute("INSERT OR REPLACE INTO meta VALUES('night',?)",(today,))


def parse(path):
    if not path.resolve().is_relative_to(SKILLS.resolve()) or path.stat().st_size>100000:
        raise ValueError()
    text = path.read_text(encoding='utf-8-sig')
    start,head,body = text.split('---',2)
    if start.strip() or not body.strip():
        raise ValueError()
    meta = {}
    for line in head.splitlines():
        if ':' in line and not line.startswith(' '):
            k,v = line.split(':',1)
            meta[k] = v.strip(" '\">|")
        elif line.startswith(' ') and meta:
            meta[k] += ' '+line.strip()
    if not meta.get('name') or not meta.get('description'):
        raise ValueError()
    scripts=[f.name for f in (path.parent/'scripts').glob('*.expr') if not f.is_symlink()]
    return dict(name=meta['name'],scripts=scripts,description=meta['description'],steps=body.strip()[:4000],
                when=meta.get('when_to_use',meta.get('when to use','')))


def catalog(folder=None):
    folder=folder or SKILLS
    result=[]
    for path in folder.glob('*/SKILL.md'):
        try:
            result.append(parse(path))
        except (ValueError,OSError):
            continue
    return result


def matches(task):
    return [x for x in catalog() if words(task)&words(x['description']+' '+x['when'])][:4]


def promote(c,name):
    if not re.fullmatch('ring-[a-f0-9]{12}',name):
        raise ValueError()
    src=PENDING/name/'SKILL.md'
    dest=SKILLS/name/'SKILL.md'
    item=parse(src)
    if item['name']!=name or len(item['steps'].splitlines())<3:
        raise ValueError()
    dest.parent.mkdir(exist_ok=True)
    src.replace(dest)
    c.execute('UPDATE rings SET kept=1 WHERE skill=?',(name,))


def lineage(c,agent=None):
    sql="""SELECT r.*, count(j.job) uses,
    coalesce(round(avg(j.success+j.rating*2+j.review+j.metric),2),0) fitness
    FROM recipes r LEFT JOIN rings j ON r.id=j.recipe"""
    rows=c.execute(sql+(' WHERE r.agent=?' if agent else '')+
                   ' GROUP BY r.id ORDER BY fitness DESC,r.id DESC', (agent,) if agent else ())
    return [dict(row) for row in rows]


def plant(c,job,agent,p,task):
    previous=c.execute('SELECT recipe FROM run_recipe WHERE job=?',(job,)).fetchone()
    if previous:
        return dict(c.execute('SELECT * FROM recipes WHERE id=?',tuple(previous)).fetchone())
    rows=[x for x in lineage(c,agent) if not x['pruned']]
    n,seeds=c.execute("""SELECT count(*), coalesce(sum(seed),0) FROM run_recipe j
                         JOIN recipes r ON j.recipe=r.id WHERE r.agent=?""",(agent,)).fetchone()
    trial=bool(p.get('growth') and (seeds+1)*10 <= (n+1)*3)
    if rows and not trial:
        chosen=next((x for x in rows if not x['seed']),None)
        if p.get('growth') and rows[0]['seed'] and rows[0]['fitness']>0:
            # Adopt the winning recipe as a stable branch.
            winner=rows[0]
            if not chosen or winner['fitness']>chosen['fitness']:
                c.execute("INSERT INTO recipes(agent,season,genes,parents,seed) VALUES(?,?,?,?,0)",
                          (agent,n+1,winner['genes'],str(winner['id'])))
                chosen=dict(c.execute('SELECT * FROM recipes WHERE id=last_insert_rowid()').fetchone())
        if chosen:
            c.execute('INSERT INTO run_recipe VALUES(?,?)',(job,chosen['id']))
            return chosen
    genes=dict(prompt='Give a concrete next step',skills=[x['name'] for x in matches(task)],
               model=p.get('main',''),minutes=0,format='short paragraphs')
    parents=[]
    if rows:
        parents=[r['id'] for r in rows[:2]]
        genes={key:json.loads(random.choice(rows[:2])['genes'])[key] for key in genes}
        variants=dict(prompt=['Start with constraints','Lead with the result','Ask one checking question'],
                      skills=[[],[x['name'] for x in matches(task)]],
                      model=[v for v in (p.get('backup'),p.get('main')) if v],
                      minutes=[0,5,10],format=['checklist','numbered steps','brief memo'])
        key=random.choice([k for k,v in variants.items() if any(x!=genes[k] for x in v)])
        genes[key]=random.choice([v for v in variants[key] if v!=genes[key]])
        if len(rows)>=6:
            loser=next((x for x in reversed(rows) if x['seed']),None)
            if loser:
                c.execute('UPDATE recipes SET pruned=1 WHERE id=?',(loser['id'],))
    cur=c.execute('INSERT INTO recipes(agent,season,genes,parents,seed) VALUES(?,?,?,?,?)',
                  (agent,n+1,json.dumps(genes),','.join(map(str,parents)),int(trial)))
    c.execute('INSERT INTO run_recipe VALUES(?,?)',(job,cur.lastrowid))
    return dict(c.execute('SELECT * FROM recipes WHERE id=?',(cur.lastrowid,)).fetchone())


def reflect(c,job,agent,result,ok,limit=0):
    jid=job['id']
    row=c.execute('SELECT recipe FROM run_recipe WHERE job=?',(jid,)).fetchone()
    steps=[r[0] for r in c.execute("SELECT detail FROM traces WHERE job=? AND phase='act'",(jid,))]
    blocks=[r[0] for r in c.execute("SELECT detail FROM traces WHERE job=? AND phase='blocked'",(jid,))]
    worked=', '.join(steps) if ok and steps else 'Recorded the attempt'
    failed='No verified failure' if ok else 'Could not complete the task'
    if blocks:
        failed='Unavailable or denied tool'
    reusable=bool(ok and not blocks and job['kind']!='test' and steps and words(job['input']))
    lesson=f'Worked: {worked}. Failed: {failed}. Reusable procedure: {"yes" if reusable else "no"}.'
    name=''
    if reusable:
        topic=' '.join(sorted(words(job['input']))[:8])[:100]
        name='ring-'+hashlib.sha256((agent+topic).encode()).hexdigest()[:12]
        path=PENDING/name/'SKILL.md'
        path.parent.mkdir(parents=True,exist_ok=True)
        procedures={'spawn':'delegate a bounded draft and inspect its return','list':'check available workspace files',
                    'read':'read the relevant workspace document','calendar':'check scheduled commitments',
                    'draft':'prepare an internal draft','email_draft':'prepare an email for review'}
        sequence=' Then '.join(procedures.get(x,'request approval for '+x) for x in steps)
        path.write_text(f"""---
name: {name}
description: {topic}
when_to_use: Repeat a checked {agent} workflow
---
1. Recall relevant shared and private notes for the task.
2. For {topic}, {sequence}. Keep current permissions.
3. Verify the deliverable against the goal and flag missing evidence.
""",encoding='utf8')
        tested=parse(path)
        if tested['description']!=topic or not words(topic)&words(tested['description']) or len(tested['steps'].splitlines())<3:
            raise ValueError()
    c.execute("""INSERT OR REPLACE INTO rings(job,agent,recipe,success,reflection,skill,created)
                 VALUES(?,?,?,?,?,?,?)""",(jid,agent,row[0] if row else None,1 if ok else -1,lesson,name,time.time()))
    remember(c,agent,job['input'][:300]+' · '+result[:800])
    if name and limit:
        n=c.execute("SELECT count(*) FROM rings WHERE agent=? AND skill!=''",(agent,)).fetchone()[0]
        if n*limit//100>(n-1)*limit//100:
            promote(c,name)
    return lesson


