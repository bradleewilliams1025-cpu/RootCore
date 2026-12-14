"""The same ordered fields, options and defaults drive both clients."""
import builder as b
import services as s


def fields(raw,step,found):
    q=b.Q
    p=b.clean(raw)
    rows=[]
    def add(key,title,kind='text',options=None,value=None):
        rows.append(dict(key=key,title=title,kind=kind,options=options or [],
                         value=p.get(key,'') if value is None else value))
    shape=p['shape']
    default=q['shapes'][shape][0]
    if step==0:
        add('full','Full company · 24 departments, 120 workers (new schedules off)','check')
        if p['simple']:
            add('simple','Keep a small team with Titan and approved hires (uncheck to build my company)','check')
        add('shape',q['shape'],'select',list(q['shapes']))
        for k,label in q['identity'].items():
            add(k,label)
    if step==1:
        add('types','Business activities','multi',b.TYPES)
        add('goal',q['goal'],'long')
    if step==2 and shape!='Solo creator':
        add('count',f'How many units? One per {default}.','count',value=len(p['units']))
        for i,unit in enumerate(p['units']):
            for k,label in q['unit'].items():
                kind={'type':'select','colour':'color','platforms':'multi','auto':'percent','posts':'number'}.get(k,'text')
                opts=q['units'] if k=='type' else b.PLATFORMS if k=='platforms' else []
                add(f'units.{i}.{k}',f'{i+1} · {label}',kind,opts,unit[k])
    if step==3:
        saved=s.secrets()
        for k in s.CLOUD:
            add(k,k,'secret',['Key'])
        available=[*s.LOCAL,'ChatGPT',*[k for k in s.CLOUD if k in saved]]
        add('enabled','Enabled brains','multi',available)
        for key,label in [('main','Main brain'),('backup','Backup brain')]:
            add(key,label,'select',['',*available])
    if step==4:
        for name,(title,guide,*keys) in q['channels'].items():
            path='channels.'+name+'.'
            rule=p['channels'].get(name,{})
            add(path+'enabled',title,'check',value=rule.get('enabled',name=='web'))
            add('channel.'+name,guide,'channel',keys+['Owners'] if keys else [])
            if keys:
                add(path+'agents','Reachable names, comma separated',value=rule.get('agents','Titan'))
                for i,label in enumerate(['Quiet from','Until']):
                    add(path+'quiet.'+str(i),label,'time',value=rule.get('quiet',['00:00']*2)[i])
    if step==5:
        for item in s.CAT:
            add(item['name'],item['name'],'connector',item['fields'])
    if step==6:
        for k,label in q['work'].items():
            add(k,label,{'schedule':'select','heavy':'fixed','silent':'fixed'}.get(k,'time'),list(b.INTERVAL))
    if step==7:
        for k,label in q['safety'].items():
            add(k,label,'fixed' if k in ('spending','deleting') else 'check')
        add('demo','Run first goal after setup using enabled brains','check')
    return rows

