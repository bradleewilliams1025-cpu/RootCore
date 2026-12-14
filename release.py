"""Scan the exact public file set before creating a release."""
from pathlib import Path
import re
import tempfile
import zipfile

BASE = Path(__file__).resolve().parent
FILES = """
.gitignore .github/ISSUE_TEMPLATE/bug.md .github/ISSUE_TEMPLATE/idea.md
README.md BUILD-NOTES.md CONTRIBUTING.md SECURITY.md LICENSE NOTICE VERSION
assets/emblem.png assets/welcome.png assets/home.png assets/splash.png
builder.py gateway.py growth.py operations.py release.py rootcore.py runtime.py
services.py setupflow.py splash.py test_roots.py toolshed.py trunk_checks.py
install.ps1 install.sh install-autostart.ps1 rootcore.cmd start-rootcore.ps1
questions.json roots/roots.json roots/titan.md connectors/catalog.json
skills/goal-planning/SKILL.md web/index.html web/roots.js web/trunk.html
web/trunk.js web/manifest.webmanifest web/sw.js web/tree.jpg
""".split()
FILES += ['channels/'+x+'.py' for x in '__init__ discord email matrix signal slack sms teams telegram whatsapp'.split()]
FILES += ['seedbank/'+x+'.json' for x in 'content finance outreach research store support'.split()]
FILES += ['assets/roots/'+k+'.jpg' for k in ('titan','oak','forge','sage')]
FILES += ['assets/growth/'+k+'.svg' for k in ('seed-to-forest','growth-rings','root-system','growth-cycle','growth-cycle-animated')]
FILES += ['assets/canopy-map.jpg','assets/full-company.png','docs/proof-full-company.md','proof.py','.gitattributes']
RULES = {
    'email': rb'[\w.+-]+@[\w.-]+\.[a-z]{2,}',
    'long token': rb'[a-z0-9_-]{32,}|[a-z0-9+/]{40,}={0,2}',
    'key': rb'-----BEGIN [A-Z ]*PRIVATE KEY|(?:sk-|ghp_|xox[baprs]-|AKIA|AIza)[\w-]{12,}',
    'credential': rb"""(?:password|secret|api[_-]?key|token)["']?\s*[:=]\s*["'][^"'\r\n]{8,}["']""",
    'machine path': rb'[a-z]:\\(?:users|[\w-]+)\\',
}


def scan(files):
    failures = []
    for name, data in files.items():
        # Standard JPEG AC Huffman symbols in the project emblem.
        if name.endswith('.jpg'):
            symbols = b'CDEFGHIJSTUVWXYZ' + b'cdefghijstuvwxyz'
            for offset in (288, 505):
                if data[offset:offset+32] == symbols:
                    data = data[:offset]+b' '*32+data[offset+32:]
        for rule, pattern in RULES.items():
            if re.search(pattern, name.encode()+b'\n'+data, re.I):
                failures.append(f'{name} ({rule})')
    if failures:
        raise ValueError('Release blocked. Review '+', '.join(failures))


def package():
    files = {}
    for name in FILES:
        source = BASE/name
        if source.resolve() != source:
            raise ValueError(name)
        files[name] = source.read_bytes()
    scan(files)
    version = files['VERSION'].decode().strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+-alpha',version):
        raise ValueError('Unexpected version')
    folder = BASE/'dist'
    folder.mkdir(exist_ok=True)
    target = folder/f'RootCore-{version}.zip'
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        archive = Path(temp)/target.name
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                z.writestr(name,data)
        with zipfile.ZipFile(archive) as z:
            if {n:z.read(n) for n in z.namelist()} != files:
                raise ValueError('Archive verification failed')
        archive.replace(target)
    print(f'{len(files)} files scanned and verified. {target.name}')


if __name__=='__main__':
    package()
