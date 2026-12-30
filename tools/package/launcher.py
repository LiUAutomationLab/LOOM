"""The `loom-cad` command of the installed package. The app writes beside its own files, so it runs from a copy in the user's folder."""
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from importlib.metadata import version
from pathlib import Path

APP = Path(__file__).with_name('app.zip')
HOME = Path(os.environ.get('LOOM_HOME') or Path.home() / 'LOOM')
NOTE = HOME / '.shipped.json'      # what the last set-up wrote: the version, and a digest of every file


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def set_up(now: str) -> None:
    """Write this version's files. A model the user changed is kept, and so is every file the package did not bring."""
    before = json.loads(NOTE.read_text('utf-8')) if NOTE.is_file() else {'version': '', 'files': {}}
    if before['version'] == now:
        return
    if not NOTE.is_file() and HOME.is_dir() and any(HOME.iterdir()):
        raise SystemExit(f'{HOME} already holds other files. Move it, or name another folder in the LOOM_HOME environment variable.')
    print(f'Setting up LOOM {now} in {HOME} ...', flush=True)
    HOME.mkdir(parents=True, exist_ok=True)
    started = {'version': '', 'files': before['files']}
    NOTE.write_text(json.dumps(started), 'utf-8')      # a set-up that is cut short is done again next time
    shipped = {}
    with zipfile.ZipFile(APP) as archive:
        # the built interface last, so that it is not dated older than its source
        for name in sorted((n for n in archive.namelist() if not n.endswith('/')), key=lambda n: (n.startswith('ui/dist/'), n)):
            data, target = archive.read(name), HOME / name
            shipped[name] = digest(data)
            if name.startswith('model_library/') and target.is_file() and digest(target.read_bytes()) not in (shipped[name], before['files'].get(name)):
                print('  kept your version of', name)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    for name, old in before['files'].items():      # brought by an older version and not by this one
        target = HOME / name
        if name not in shipped and target.is_file() and digest(target.read_bytes()) == old:
            target.unlink()
    NOTE.write_text(json.dumps({'version': now, 'files': shipped}), 'utf-8')


def main() -> None:
    words = sys.argv[1:] or ['start', '--open']
    if words[0] in ('update', 'stable'):
        raise SystemExit('To update, run the install command of the newer version from the LOOM page.')
    set_up(version('loom-cad'))
    try:
        code = subprocess.call([sys.executable, '-s', '-B', '-m', 'mtstudio.studio.studio_ctl', *words], cwd=HOME)
    except KeyboardInterrupt:
        code = 0
    raise SystemExit(code)
