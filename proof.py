"""Windows proof. Run in an empty extracted checkout with no data directory."""
import ctypes as ct
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time

BASE = Path(__file__).resolve().parent
if __name__ != '__main__' or os.name != 'nt' or (BASE/'data').exists():
    raise SystemExit('Use a clean Windows extraction with no data directory.')
os.environ.update(ROOTCORE_HOST='127.0.0.1',ROOTCORE_PORT='18995',ROOTCORE_TOKEN='')
sys.argv.append('--test')
import gateway as g
import rootcore as cli

assert g.b.INTERVAL['light']==720
server=threading.Thread(target=g.boot,daemon=True)
server.start()
for _ in range(100):
    if g.WORKER and g.WORKER.is_alive():
        break
    time.sleep(.1)
assert server.is_alive() and g.WORKER
subprocess.run([sys.executable,'-B','rootcore.py','grow','--full'],cwd=BASE,
               check=True,creationflags=g.s.FLAGS,capture_output=True)
p=g.s.load(g.b.PROFILE)
assert not p['active_workers'] and not p['enabled'] and not p['main']
p.update({'from':'00:00','until':'00:00'})
g.s.save(g.b.PROFILE,p)
assert len(g.b.WORKERS)==120
counter=peak=children=windows=samples=0
mutex=threading.Lock()
original=g.perform
def measure(*args):
    global counter,peak
    with mutex:
        counter+=1
        peak=max(peak,counter)
    try:
        original(*args)
    finally:
        with mutex:
            counter-=1
g.perform=measure

def audit(event,args):
    global children
    if event=='subprocess.Popen':
        children+=1
sys.addaudithook(audit)

@ct.WINFUNCTYPE(ct.c_int,ct.c_void_p,ct.c_void_p)
def inspect(hwnd,_):
    global windows
    pid=ct.c_ulong()
    ct.windll.user32.GetWindowThreadProcessId(ct.c_void_p(hwnd),ct.byref(pid))
    if pid.value==os.getpid() and ct.windll.user32.IsWindowVisible(ct.c_void_p(hwnd)):
        windows+=1
    return 1

start=time.monotonic()
result=cli.api('workers',workers=sorted(g.b.WORKERS),enabled=True)
assert result['enabled']==120
while time.monotonic()-start < 600:
    if not ct.windll.user32.EnumWindows(inspect,0):
        raise RuntimeError('Desktop sampling unavailable')
    samples+=1
    time.sleep(.25)
duration=time.monotonic()-start
with g.db() as c:
    jobs=c.execute('SELECT * FROM jobs').fetchall()
    rings=c.execute('SELECT count(*) FROM rings').fetchone()[0]
    counts=[sum(j['root']==k for j in jobs) for k in g.b.WORKERS]
    done=sum(j['status']=='done' and j['model']=='Offline planning template' for j in jobs)
    attempts=sum(j['tries'] for j in jobs)
    assert g.WORKER.is_alive()
    g.SERVER.shutdown()
# PROCESS_MEMORY_COUNTERS starts with two DWORDs, then PeakWorkingSetSize.
buf=ct.create_string_buffer(8+8*ct.sizeof(ct.c_size_t))
if not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),buf,len(buf)):
    raise ct.WinError()
memory=ct.c_size_t.from_buffer(buf,8).value
summary=dict(seconds=round(duration,2),jobs=len(jobs),completed=done,attempts=attempts,
             minimum=min(counts),maximum=max(counts),rings=rings,peak_concurrency=peak,
             samples=samples,visible=windows,children=children,peak_bytes=memory)
print(json.dumps(summary),flush=True)
assert len(jobs)==done==attempts==rings==120 and min(counts)==max(counts)==1
assert peak==1 and windows==children==0 and memory<256*1024**2
