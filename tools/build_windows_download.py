"""Build the Windows download: one zip with Python, the packages, the interface and the models. Unpack it and double-click Start.

    .venv\\Scripts\\python tools\\build_windows_download.py [--out output\\windows]

It packs the commit that is checked out (HEAD), so commit first. It takes Python from the one .venv was made from, so nothing but the
packages in requirements.txt is downloaded. Needs: a built interface (ui/dist). Left out on purpose, because their licences ask more of
whoever hands them on: PyMuPDF (AGPL) and the Kokoro voice (it brings eSpeak NG, GPL). Nothing is signed, so Windows warns the first time.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOT_SHIPPED = ('pymupdf', 'kokoro-onnx')
COPYLEFT = re.compile(r'\bA?GPL|GNU (Affero )?General Public', re.I)
PYTHON_PARTS_LEFT_OUT = {'Doc', 'include', 'libs', 'tcl', 'Scripts', 'share', 'Tools', '__pycache__'}
LIBRARY_LEFT_OUT = {'test', 'idlelib', 'tkinter', 'turtledemo', 'site-packages', 'ensurepip', '__pycache__'}
REPOSITORY_LEFT_OUT = (':!Testing', ':!tests', ':!ui/test*', ':!ui/page', ':!docs/launch', ':!docs/presentation', ':!docs/history', ':!docs/audits', ':!.github')

START = '''@echo off
title {app}
cd /d "%~dp0app"
echo {app} is starting. The first model takes a little longer.
echo Keep this window open while you work. Close it to stop {app}.
"%~dp0python\\python.exe" -s -B -m mtstudio.studio.studio_ctl start --open
if errorlevel 1 pause
'''
READ_ME = '''{app} {version} for Windows (64-bit)

1. Unpack the whole zip into a folder you may write in, for example Documents. Keep the path short.
2. Double-click "Start {app}.cmd". Your browser opens {app}.
3. Close the black window to stop it.

Windows may say "Windows protected your PC", because this download is not signed. Choose More info, then Run anyway, only if you got the zip
from the project's own page. On a work or school PC, its rules may block "Start {app}.cmd" altogether: ask the people who manage it.

Your models are in app\\model_library\\User Library. To move to a newer version, unpack it into a new folder and copy your own projects over.
Not in this download: reading PDF drawings, and the Kokoro voice. The full setup in the README has them.
To remove {app}, delete the folder.
'''


def git(*words: str) -> bytes:
    return subprocess.run(['git', '-C', str(ROOT), *words], check=True, capture_output=True).stdout


def packages() -> list[str]:
    """What requirements.txt pins, and its `# optional:` lines, without those that are not handed on."""
    lines = (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()
    wanted = [line.strip() for line in lines if line.strip() and not line.startswith('#')]
    wanted += [found.group(1) for line in lines if (found := re.match(r'#\s*optional:\s*(\S+)', line))]
    return [row for row in wanted if not row.lower().startswith(NOT_SHIPPED)]


def licences(site: Path) -> list[tuple[str, str]]:
    rows = []
    for info in sorted(site.glob('*.dist-info')):
        text = (info / 'METADATA').read_text(encoding='utf-8', errors='replace').split('\n\n')[0]
        name = re.search(r'^Name: (.+)$', text, re.M).group(1)
        said = ' / '.join(dict.fromkeys(line.split(' :: ')[-1].strip()[:160] for line in re.findall(r'^(?:License-Expression|License|Classifier: License ::): ?(.+)$', text.replace('License :: ', 'License ::: '), re.M)))
        rows.append((name, said or 'see its files in python/Lib/site-packages'))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=ROOT / 'output' / 'windows')
    args = parser.parse_args()
    if sys.platform != 'win32':
        raise SystemExit('Run this on Windows: it packs a Windows Python.')
    if not (ROOT / 'ui' / 'dist' / 'index.html').is_file():
        raise SystemExit('Build the interface first: cd ui, npm ci, npm run build')
    app = re.search(r'<title>([^<]+)</title>', (ROOT / 'ui' / 'index.html').read_text(encoding='utf-8')).group(1).strip()
    version = json.loads((ROOT / 'ui' / 'package.json').read_text(encoding='utf-8'))['version']
    name = f'{app.replace(" ", "")}-{version}-windows'
    folder = args.out / name
    if folder.exists():
        raise SystemExit(f'{folder} is already there: move or delete it first.')
    folder.mkdir(parents=True)

    print('Python ...', flush=True)
    base = Path(sys.base_prefix)
    shutil.copytree(base, folder / 'python', ignore=lambda at, names: [n for n in names if (Path(at) == base and n in PYTHON_PARTS_LEFT_OUT) or (Path(at) == base / 'Lib' and n in LIBRARY_LEFT_OUT) or n == '__pycache__'])
    site = folder / 'python' / 'Lib' / 'site-packages'
    print('Packages ...', flush=True)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '--no-compile', '--target', str(site), *packages()], check=True)
    rows = licences(site)
    copyleft = [row for row in rows if COPYLEFT.search(row[1]) and 'LGPL' not in row[1].upper() and 'lesser' not in row[1].lower()]
    if copyleft:
        raise SystemExit(f'These packages are under a GPL licence, so the download may not simply carry them: {copyleft}')
    shutil.rmtree(site / 'bin', ignore_errors=True)

    print('The app ...', flush=True)
    with tarfile.open(fileobj=io.BytesIO(git('archive', '--format=tar', 'HEAD', '--', '.', *REPOSITORY_LEFT_OUT))) as archive:
        archive.extractall(folder / 'app', filter='data')
    shutil.copytree(ROOT / 'ui' / 'dist', folder / 'app' / 'ui' / 'dist', copy_function=shutil.copy)     # dated now, so the Studio does not call it older than its source
    (folder / f'Start {app}.cmd').write_text(START.format(app=app), encoding='ascii', newline='\r\n')
    (folder / 'READ ME.txt').write_text(READ_ME.format(app=app, version=version), encoding='utf-8', newline='\r\n')
    (folder / 'PACKAGES.txt').write_text('Packages in this download and their licences. Each licence text is in python\\Lib\\site-packages.\ncadquery-ocp carries Open CASCADE Technology, under the LGPL 2.1 with the Open CASCADE exception: https://dev.opencascade.org\n\n' + '\n'.join(f'{a}: {b}' for a, b in rows) + '\n', encoding='utf-8', newline='\r\n')
    shutil.copy2(ROOT / 'LICENSE', folder / 'LICENSE.txt')

    print('The zip ...', flush=True)
    longest = 0
    with zipfile.ZipFile(args.out / f'{name}.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zipped:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                inside = path.relative_to(args.out).as_posix()
                longest = max(longest, len(inside))
                zipped.write(path, inside)
    size = sum(path.stat().st_size for path in folder.rglob('*') if path.is_file())
    print(f'{args.out / (name + ".zip")}: {os.path.getsize(args.out / (name + ".zip")) / 1e6:.0f} MB, {size / 1e6:.0f} MB unpacked, longest path inside {longest}')


if __name__ == '__main__':
    main()
