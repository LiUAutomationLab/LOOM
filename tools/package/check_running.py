"""Check a LOOM that the installed package started: the page answers, a model builds, and an edited size reaches the STEP file.

    python check_running.py PORT LOOM_FOLDER
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

port, folder = sys.argv[1], Path(sys.argv[2])
MODEL = 'User Library/Table/TableAssembly.mt'


def get(address: str) -> bytes:
    with urllib.request.urlopen(f'http://127.0.0.1:{port}{address}', timeout=300) as reply:
        return reply.read()


def step() -> str:
    return get('/api/library/export?' + urllib.parse.urlencode({'path': MODEL, 'format': 'step'})).decode('utf-8', 'replace')


for _ in range(60):
    try:
        page = get('/').decode()
        break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit('LOOM did not answer within a minute')
script = re.search(r'src="(/assets/[^"]+\.js)"', page).group(1)
assert len(get(script)) > 100_000, 'the interface is missing'
assert json.loads(get('/api/library')), 'the library is empty'
before = step()
assert before.count('MANIFOLD_SOLID_BREP') == 4, 'the table should have four different solids'
path = folder / 'model_library' / MODEL
text = path.read_text(encoding='utf-8')
assert text.count('default 1.6 m') == 1
path.write_text(text.replace('default 1.6 m', 'default 2 m'), encoding='utf-8')
after = step()
wide = re.compile(r"CARTESIAN_POINT\('',\((?:-?1000\.|2000\.),")
assert not wide.search(before) and wide.search(after), 'the edited length did not reach the STEP file'
print('The page, the library, a model, an edit and a STEP file: all fine')
