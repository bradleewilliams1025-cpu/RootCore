"""RootCore foreground CLI. All actual work stays in the gateway."""
import argparse
import getpass
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

import services as s
import splash

URL='http://'+os.getenv('ROOTCORE_HOST','127.0.0.1')+':'+os.getenv('ROOTCORE_PORT','8800')


def api(key,**data):
    headers={'X-RootCore':'1'}
    if os.getenv('ROOTCORE_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['ROOTCORE_TOKEN']
    req=urllib.request.Request(URL+'/api/'+key,json.dumps(data).encode() if data else None,headers)
    with urllib.request.build_opener(s.NoRedirect(),urllib.request.ProxyHandler({})).open(req,timeout=40) as r:
        return json.load(r)


def start():
    try:
        return api('status')
    except urllib.error.HTTPError:
        raise
    except OSError:
        pass
    exe=sys.executable
    if os.name=='nt':
        exe=str(s.Path(exe).with_name('pythonw.exe'))
    proc=subprocess.Popen([exe,'gateway.py','--no-browser'],cwd=s.BASE,
        creationflags=s.FLAGS| getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0),
        start_new_session=os.name!='nt',stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(50):
        time.sleep(.2)
        if proc.poll() is not None:
            break
        try:
            return api('status')
        except OSError:
            pass
    raise RuntimeError('Gateway unavailable')


def choice(label,options,value,multi=False):
    items=list(options) if not isinstance(options,dict) else list(options.keys())
    print(label)
    for i,key in enumerate(items,1):
        text=options[key] if isinstance(options,dict) else key
        print(f'  {i}. {text or "Automatic local"}')
    while True:
        raw=input(f'Number{"s separated by commas" if multi else ""} [{value}] > ').strip()
        if not raw:
            return value
        if multi and raw=='0':
            return []
        nums=raw.split(',')
        if all(n.strip().isdigit() and 1<=int(n)<=len(items) for n in nums):
            selected=[items[int(n)-1] for n in nums]
            return selected if multi else selected[0]


def ask(row):
    k,title,kind,opts,value=(row[x] for x in ('key','title','kind','options','value'))
    if kind=='fixed':
        print(title,value,'(locked)')
        return value
    if kind in ('secret','channel','connector'):
        if input(title+' · configure/test? [y/N] ').lower()=='y':
            if opts:
                values={x:getpass.getpass(x+' (blank keeps saved value) > ') for x in opts}
                api('credentials',name=k,values=values)
            if kind=='channel' and input('Approve sending Titan’s hello? [y/N] ').lower()=='y':
                print(api('hello',channel=k[8:],approve=True)['message'])
            if kind=='connector' and input('Approve read-only test? [y/N] ').lower()=='y':
                print(api('test',name=k)['message'])
        return None
    if kind=='check':
        return choice(title,['Yes','No'],'Yes' if value else 'No')=='Yes'
    if kind in ('multi','select'):
        return choice(title,opts,value,kind=='multi')
    raw=input(f'{title} [{value}] > ').strip()
    return int(raw or value) if kind in ('count','percent','number') else raw or value


def assign(p,key,value):
    parts=key.split('.')
    obj=p
    for part in parts[:-1]:
        if isinstance(obj,list):
            obj=obj[int(part)]
        else:
            obj=obj.setdefault(part,['00:00']*2 if part=='quiet' else {})
    obj[int(parts[-1]) if isinstance(obj,list) else parts[-1]]=value


def open_page(path):
    if os.name=='nt':
        os.startfile(URL+path)
    else:
        webbrowser.open(URL+path)


def simple():
    owner=input('Your name (optional) > ').strip()
    goal=''
    while not goal:
        goal=input('What do you want help with? > ').strip()
    found=api('detect',run=True)
    options={name:f'{name} · {model}' for name,model in found.items()}
    options['']='Offline planning template'
    main=choice('Brain · local first. ChatGPT sends prompts to Codex.',options,next(iter(options)))
    api('simple',owner=owner,goal=goal,main=main)
    print('Talk to Titan · '+URL)
    open_page('/')


def grow():
    result=api('grow',full=True)
    print(result['departments'],'departments ·',result['workers'],'workers ·',result['enabled'],'scheduled ·',URL+'/#team')


def setup():
    print(splash.ansi())
    mode=choice('Set up here in the terminal, or open the setup page in your browser?',
                ['Terminal','Browser'],'Terminal')
    state=start()
    if not state['version'].startswith('0.3'):
        print('An older gateway is running. Restart it before using Trunk.')
        return
    if mode=='Browser':
        open_page('/setup')
        return
    config=api('setup')
    if config.get('fresh'):
        doors=['Start simple (recommended)','Build my company','Full company']
        door=choice('How would you like to begin?',doors,doors[0])
        if door==doors[2]:
            grow()
            return open_page('/#team')
        if door==doors[0]:
            return simple()
    q=config['questions']
    p=dict({'shape':'Company','units':[]},**config['profile'])
    step=config['step']
    while step<9:
        print('\033[38;2;226;183;90m'+q['steps'][step]+'\033[0m')
        if step==2 and p['shape']=='Solo creator':
            p['units']=[dict(name=p['company'],type='channel')]
            step+=1
            continue
        if step==3:
            found=api('detect',run=True)
            print('Detected',found,'RAM',config['ram'],'GB')
            if not p.get('scanned'):
                p.update(enabled=list(found),main=next(iter(found),''),backup=next(iter(list(found)[1:]),''),scanned=True)
            print('Enabled cloud brains may incur charges. Set daily limits in Settings.')
        if step==6:
            print('Equal times disable quiet hours. Choose 4–6 quiet hours for the longest schedule.')
        if step==4:
            print('Enable polling and automatic replies only for private, allowed owners.')
        if step==8:
            for x in api('preview',profile=p)['team']:
                print(x['name'],'·',x['role'],x['unit'])
        fields=api('fields',profile=p,step=step)
        i=0
        while i<len(fields):
            row=fields[i]
            value=ask(row)
            k=row['key']
            if k=='count':
                p['units']=p['units'][:max(0,value)]
                while len(p['units'])<value:
                    p['units'].append(dict(type=q['shapes'][p['shape']][0]))
                fields=api('fields',profile=p,step=step)
            elif value is not None:
                assign(p,k,value)
                if k=='shape' and (not p.get('types') or row['value']!=value):
                    p['types']=[q['shapes'][value][1]]
                if k in ('main','backup') and value and value not in p['enabled']:
                    p['enabled'].append(value)
            elif row['kind']=='secret':
                fields=api('fields',profile=p,step=step)
            api('save',profile=p,step=step)
            i+=1
        action=choice('Continue?',['Next','Back','Pause'],'Next') if step<8 else choice('Activate schedules and build?',['Build','Back','Pause'],'Pause')
        if action=='Pause':
            return
        if action=='Build':
            result=api('build',profile=p)
            print(len(result['team']),'teammates ·',URL)
            return
        step=max(0,step+(-1 if action=='Back' else 1))
        if action=='Back' and step==2 and p['shape']=='Solo creator':
            step=1


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding='utf8')
    parser=argparse.ArgumentParser(prog='rootcore')
    parser.add_argument('command',choices='start stop status ask setup doctor skills grow'.split())
    parser.add_argument('args',nargs='*')
    parser.add_argument('--full',action='store_true')
    args=parser.parse_args()
    if args.full != (args.command=='grow'):
        parser.error('Use grow --full')
    if args.command=='grow':
        start()
        return grow()
    if args.command=='setup':
        return setup()
    if args.command=='start':
        result=start()['version']
    elif args.command=='stop':
        result=api('stop',confirm=True)
    elif args.command=='ask':
        jid=api('ask',text=' '.join(args.args))['job']
        for _ in range(600):
            item=next((x for x in api('jobs') if x['id']==jid),None)
            if item and item['status'] in ('done','failed'):
                print(item['result'],item['model'])
                return
            time.sleep(1)
        result={'queued':jid}
    elif args.command=='skills':
        result=api('skills')['installed']
    else:
        result=api(args.command)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,KeyError):
        sys.exit('Check gateway status and field values. Saved answers are retained.')

