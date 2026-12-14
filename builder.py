import re
from services import BASE, DATA, LOCAL, CLOUD, load, save, secrets

PROFILE = DATA / 'profile.json'
DRAFT = DATA / 'setup.json'
SCHEDULES = DATA / 'schedules.json'
ROOTS = load(BASE / 'roots/roots.json')
TEAM = BASE / 'team'
TEAM.mkdir(exist_ok=True)
for key, root in ROOTS.items():
    root.update(awake=True, root=key)
    if key != 'titan':
        root['words']['idle'] = 'Ready for a goal.'

TYPES = dict(Content='Content', Shop='Online shop', Agency='Services or agency',
             SaaS='App or SaaS', Local='Local business', Personal='Personal productivity', Other='Other')
PLATFORMS = 'TikTok YouTube Instagram Facebook X LinkedIn Pinterest Threads'.split()
INTERVAL = {'none': 0, 'light': 720, 'standard': 240, '18–20 h': 60}


Q = load(BASE/'questions.json')


def migrate(raw):
    data = dict(raw)
    if 'brands' in data:
        data['units'] = [dict(x, type='brand') for x in data.pop('brands')]
    data['growth'] = data.pop('evo'+'lution', data.get('growth', False))
    return data


def clean(raw, final=False):
    raw = migrate(raw)
    def string(obj, key, default='', limit=120):
        val = obj.get(key, default)
        if not isinstance(val, str) or len(val) > limit:
            raise ValueError()
        return val.strip() if final else val

    def number(obj, key, low, high):
        return min(high, max(low, int(obj.get(key) or low)))

    def choices(obj, key, options):
        return [x for x in options if x in obj.get(key, [])]

    p = {k: string(raw, k) for k in ('company', 'owner', 'main', 'backup')}
    p.update(goal=string(raw, 'goal', limit=2000), types=choices(raw, 'types', TYPES),
             schedule=string(raw, 'schedule', 'none'), silent=True, scanned=bool(raw.get('scanned')),
             heavy=number(raw, 'heavy', 1, 1), spending=True, deleting=True,
             posting=bool(raw.get('posting', True)), emailing=bool(raw.get('emailing', True)),
             growth=bool(raw.get('growth')), units=[],
             enabled=choices(raw, 'enabled', [*LOCAL, 'ChatGPT', *CLOUD]))
    if p['schedule'] not in INTERVAL:
        raise ValueError()
    for key, default in [('from', '22:00'), ('until', '06:00')]:
        p[key] = string(raw, key, default)
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', p[key]):
            raise ValueError()
    shape = string(raw, 'shape', 'Company')
    default, sector = Q['shapes'][shape]
    p.update(shape=shape, channels={}, demo=bool(raw.get('demo', True)))
    if not p['types']:
        p['types'] = [sector]
    for name, rule in raw.get('channels', {}).items():
        if name not in Q['channels']:
            raise ValueError()
        hours = rule.get('quiet',['00:00','00:00'])
        if len(hours)!=2 or not all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', x) for x in hours):
            raise ValueError()
        p['channels'][name] = dict(quiet=hours, agents=string(rule,'agents','Titan'), enabled=bool(rule.get('enabled')))
    p['full'] = bool(raw.get('full'))
    p['active_workers'] = sorted(set(k for k in raw.get('active_workers',[]) if k in WORKERS)) if p['full'] else []
    p['simple'] = bool(raw.get('simple')) and not p['full']
    p['departments'] = [x.stem for x in sorted((BASE/'seedbank').glob('*.json'))
                        if x.stem in raw.get('departments', [])]
    units = raw.get('units', [])
    if shape=='Solo creator':
        units = [dict(name=p['company'],type=default)]
    for b in units:
        unit = {k: string(b, k) for k in ('name', 'niche', 'tone', 'lead')}
        unit['type'] = string(b,'type',default)
        if unit['type'] not in Q['units']:
            raise ValueError()
        colour = string(b, 'colour')
        unit.update(colour=colour if re.fullmatch('#[0-9a-fA-F]{6}', colour) else '#e2b75a',
                     platforms=choices(b, 'platforms', PLATFORMS),
                     posts=number(b, 'posts', 0, 100), auto=number(b, 'auto', 0, 30))
        p['units'].append(unit)
    if final:
        if not p['company'] or not p['types'] or any(not b['name'] for b in p['units']):
            raise ValueError('Add your company, business type and all unit names.')
        for name in [p['main'], p['backup']]:
            if name and (name not in p['enabled'] or (name in CLOUD and name not in secrets())):
                raise ValueError('Enable your chosen brains and save their keys first.')
        if p['main'] == p['backup'] and p['main'] or p['backup'] and not p['main']:
            raise ValueError('Choose a main brain and a different backup.')
    return p


# Six departments per executive. Each row supplies a distinct specialism.
DEPARTMENTS = {
    'titan': {'strategy':'scenario planning','partnerships':'partner evaluation',
              'product':'product discovery','governance':'policy review',
              'innovation':'experiment design','communications':'public messaging'},
    'oak': {'content':'editorial planning','outreach':'prospect research',
            'support':'customer triage','people':'team onboarding',
            'logistics':'delivery planning','quality':'service checks'},
    'forge': {'store':'merchandising','research':'evidence review',
              'engineering':'software design','infrastructure':'capacity planning',
              'data':'data analysis','design':'interface design'},
    'sage': {'finance':'budget planning','accounting':'ledger review',
             'procurement':'supplier comparison','pricing':'price analysis',
             'forecasting':'demand forecasting','risk':'risk assessment'},
}
SPECIALISTS = [('Scout','researcher','collect evidence'),('Planner','planner','sequence tasks'),
               ('Maker','writer','draft deliverables'),('Checker','reviewer','verify claims'),
               ('Reporter','analyst','summarise findings')]
WORKERS = {dept+'-'+title.lower()+'-worker' for group in DEPARTMENTS.values()
           for dept in group for title,_,_ in SPECIALISTS}


def company(team,p,add):
    for root,group in DEPARTMENTS.items():
        for dept,focus in group.items():
            seed = load(BASE/'seedbank'/(dept+'.json'),{})
            add(dept,dept.title(),seed.get('leader',dept.title()+' director'),root,root)
            team[dept].update(kind='department',skills=[focus,'delegation'],schedule='none')
            for title,role,method in SPECIALISTS:
                key = dept+'-'+title.lower()+'-worker'
                add(key,dept.title()+' '+title,dept.title()+' '+role,root,dept)
                enabled = key in p.get('active_workers',[])
                team[key].update(kind='worker',skills=[focus,method,'goal-planning'],
                                 schedule='light',enabled=enabled,model=p['main'] or 'offline',
                                 words=dict(ROOTS[root]['words'],working=method.capitalize()+'…',
                                            idle='Ready' if enabled else 'Dormant'))


def plan(p):
    team = {}
    def add(key, name, role, root, parent, unit=''):
        team[key] = dict(id=key, name=name, role=role, root=root, parent=parent, unit=unit,
                         colour=ROOTS[root]['colour'], words=ROOTS[root]['words'],
                         tools=['read','list','draft','spawn'] if not key.endswith('-worker') else ['read','list','draft'], schedule=p['schedule'], model=p['main'] or 'local')
    for key, r in ROOTS.items():
        if p.get('simple') and key != 'titan':
            continue
        add(key, r['name'], r['role'], key, '' if key == 'titan' else 'titan')
    for i, b in enumerate(p['units'], 1):
        add(f'unit-{i}', b['lead'] or f"Cedar {i}", 'Unit lead', 'oak', 'oak', b['name'])
    if p.get('full'):
        company(team,p,add)
        return team
    for path in sorted((BASE/'seedbank').glob('*.json')):
        seed = load(path)
        selected = path.stem in p.get('departments', [])
        if p.get('simple') and not selected:
            continue
        if not selected and not set(seed['types']).intersection(['*', *p['types']]) and not (
                path.stem == 'content' and any(b['posts'] for b in p['units'])):
            continue
        key, root = path.stem, seed['root']
        if p.get('simple'):
            root = 'titan'
        add(key, key.title(), seed['leader'], root, root)
        add(key+'-worker', seed['worker'], seed['worker'], root, key)
    if p.get('simple') and len(team)==1:
        team['titan']['tools'].remove('spawn')
    return team


def build(p, keep_draft=False):
    team = plan(p)
    old = load(SCHEDULES, {}).get('members', [])
    for key, role in team.items():
        save((BASE/'roots' if key in ROOTS else TEAM) / (key+'.json'), role)
    for key in set(old) - team.keys():
        if re.fullmatch('[a-z0-9-]+', key):
            (TEAM/(key+'.json')).unlink(missing_ok=True)
    minutes = INTERVAL[p['schedule']]
    if p.get('full') and p['active_workers']:
        minutes = minutes or INTERVAL['light']
    save(SCHEDULES, dict(members=list(team), minutes=minutes,
                         quiet=[p['from'], p['until']], heavy=1, jobs=[
                             dict(root=k, task=f"Draft one practical next step as {r['role']} for {r['unit'] or p['company']}.")
                             for k, r in team.items() if k not in ROOTS and
                             (not p.get('full') or r.get('enabled') or (r['unit'] and p['schedule']!='none'))]))
    save(PROFILE, p)
    if not keep_draft:
        DRAFT.unlink(missing_ok=True)
    return team


def roster():
    return {k: load((BASE/'roots' if k in ROOTS else TEAM)/(k+'.json'))
            for k in load(SCHEDULES, {}).get('members', [])}

