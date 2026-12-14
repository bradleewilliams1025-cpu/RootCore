import ctypes
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
DATA.mkdir(exist_ok=True)
VAULT = DATA / 'credentials.bin'


def load(path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8-sig'))


def protect(data, decrypt=False):
    if os.name != 'nt':
        return data

    class Blob(ctypes.Structure):
        _fields_ = [('size', ctypes.c_uint32), ('ptr', ctypes.c_void_p)]

    buf = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(buf))
    dest = Blob()
    lib = ctypes.windll.crypt32
    fn = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(dest)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(dest.ptr, dest.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(dest.ptr))


def save(path, obj):
    data = json.dumps(obj, indent=2).encode()
    if path == VAULT:
        data = protect(data)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def secrets():
    return json.loads(protect(VAULT.read_bytes(), True)) if VAULT.exists() else {}


CAT = load(BASE / 'connectors/catalog.json')
CAT += [dict(name='Brave Search',fields=['Key'],docs='https://brave.com/search/api/',test='https://brave.com',read=False)]
CLOUD = {
    'OpenAI': ('api.openai.com/v1', 'gpt-4o-mini'),
    'Anthropic': ('api.anthropic.com/v1', 'claude-sonnet-4-5'),
    'Google Gemini': ('generativelanguage.googleapis.com/v1beta/openai', 'gemini-2.5-flash'),
    'Mistral': ('api.mistral.ai/v1', 'mistral-small-latest'),
    'Groq': ('api.groq.com/openai/v1', 'llama-3.1-8b-instant'),
    'OpenRouter': ('openrouter.ai/api/v1', 'openai/gpt-4o-mini'),
    'DeepSeek': ('api.deepseek.com', 'deepseek-chat'),
    'xAI': ('api.x.ai/v1', 'grok-3-mini')
}
LOCAL = {'Ollama': 11434, 'LM Studio': 1234, 'llama.cpp': 8080, 'Local': 1235}
CODEX = shutil.which('codex.cmd') or shutil.which('codex')
FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def load_version():
    return (BASE/'VERSION').read_text(encoding='utf-8-sig').strip()


def request(url, headers=None, body=None, timeout=90, head=False):
    if body is not None:
        headers = {'Content-Type':'application/json',**(headers or {})}
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                 headers or {}, method='HEAD' if head else None)
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with client.open(req, timeout=timeout) as resp:
        return True if head else json.loads(resp.read(2_000_000))


def connector(name, values, fetch=False):
    item = next(x for x in CAT if x['name'] == name)
    if not all(values.get(k) or k.startswith('Optional') for k in item['fields']):
        raise ValueError()
    for key in ('Store URL', 'Webhook URL', 'Endpoint', 'URL'):
        if key in values and not values[key].startswith(('https://', 'http://')):
            raise ValueError()
    if not item['read']:
        if fetch:
            raise ValueError()
        try:
            request(item['test'], head=True, timeout=6)
        except urllib.error.HTTPError as e:
            if e.code >= 500:
                raise
        return 'Provider reachable · fields present only'
    token = values[item['fields'][0]]
    headers = {'Authorization': ('Bot ' if name == 'Discord' else 'Bearer ') + token}
    if name == 'Notion':
        headers['Notion-Version'] = '2022-06-28'
    data = request(item['test'], headers, timeout=10)
    if data.get('ok') is False or 'error' in data:
        raise ValueError()
    if fetch:
        # Only return a summary. Provider responses may include personal data or keys.
        return f"Read succeeded · {len(data)} top-level fields · {len(data.get('items', []))} items"
    return 'Authenticated read'


def endpoint(name):
    return f'http://127.0.0.1:{LOCAL[name]}/v1'


def local_id(name):
    return request(endpoint(name) + '/models', timeout=1)['data'][0]['id']


def ram():
    try:
        if os.name == 'nt':
            mem = (ctypes.c_ulonglong * 8)(64)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(mem):
                return round(mem[1] / 2**30)
        else:
            return round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30)
    except Exception:
        pass
    return 0


def rank_brains(found):
    """Prefer local models with the largest parameter label within a rough RAM estimate."""
    import re
    capacity = ram()
    def score(name):
        if name not in LOCAL:
            return (2,0)
        tag = re.search(r'(?<!\d)(\d+(?:\.\d+)?)b\b',str(found[name]),re.I)
        size = float(tag[1]) if tag else 0
        if capacity and size > capacity:
            return (1,size)
        return (0,-size)
    return {name:found[name] for name in sorted(found,key=score)}


def detect():
    found = {}
    for name in LOCAL:
        try:
            found[name] = local_id(name)
        except Exception:
            pass
    if CODEX:
        try:
            p = subprocess.run([CODEX, 'login', 'status'], capture_output=True,
                               timeout=15, creationflags=FLAGS)
            if not p.returncode and b'logged in' in (p.stdout+p.stderr).lower():
                found['ChatGPT'] = 'Codex'
        except Exception:
            pass
    return rank_brains(found)


def codex(prompt):
    work = DATA / 'codex-work'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        out = Path(tmp) / 'reply.txt'
        subprocess.run([CODEX, 'exec', '--skip-git-repo-check', '-s', 'read-only',
                        '--ephemeral', '-C', tmp, '-o', str(out), '-'],
                       input=prompt.encode(), capture_output=True, timeout=240,
                       creationflags=FLAGS, check=True)
        return out.read_text(encoding='utf8')


def answer(name, system, user, max_tokens=700, timeout=90):
    if name == 'ChatGPT':
        return codex(system + '\n' + user), 'Codex'
    headers = {'Content-Type': 'application/json'}
    messages = [{'role': 'user', 'content': user}]
    if name in LOCAL:
        base, model = endpoint(name), local_id(name)
    else:
        host, model = CLOUD[name]
        base = 'https://' + host
        key = secrets()[name]['Key']
        if name == 'Anthropic':
            headers.update({'x-api-key': key, 'anthropic-version': '2023-06-01'})
            data = request(base+'/messages', headers, dict(model=model, system=system,
                           messages=messages, max_tokens=max_tokens),timeout=timeout)
            return data['content'][0]['text'], model
        headers['Authorization'] = 'Bearer ' + key
    messages.insert(0, {'role': 'system', 'content': system})
    data = request(base+'/chat/completions', headers, dict(model=model, messages=messages, max_tokens=max_tokens),timeout=timeout)
    return data['choices'][0]['message']['content'], model


def route(profile, system, user):
    order = [profile.get('main', 'ChatGPT'), profile.get('backup', 'Local'), *LOCAL]
    for i, name in enumerate(dict.fromkeys(order)):
        if not name or (name in LOCAL and name not in profile.get('enabled', LOCAL)):
            continue
        try:
            reply, model = answer(name, system, user)
            if reply.strip():
                return reply.strip(), f"{name} · {model}" + (' (fallback)' if i else '')
        except Exception:
            continue
    raise RuntimeError('No model available')

