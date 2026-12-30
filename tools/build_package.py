"""Build the installable package: one wheel with the app, the built interface and the models. Works on Windows, macOS and Linux.

    python tools/build_package.py [--out output/package]

It packs the commit that is checked out (HEAD), so commit first. Needs a built interface (ui/dist). Nothing is downloaded: the packages in
requirements.txt become the wheel's own requirements. Start it with:  uvx --python 3.12 --from <the wheel> loom-cad
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path

from build_windows_download import NOT_SHIPPED, REPOSITORY_LEFT_OUT, ROOT, git

LEFT_OUT = (*REPOSITORY_LEFT_OUT, ':!docs/images')
NOT_IN_FULL = (*NOT_SHIPPED, 'ptts')      # ptts brings PyTorch, for the helper's voice only
KERNEL = 'cadquery-ocp=='
INTEL_MAC = 'sys_platform == "darwin" and platform_machine == "x86_64"'


def requirements() -> list[str]:
    lines = (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()
    needed = [line.strip() for line in lines if line.strip() and not line.startswith('#')]
    # uv takes a kernel version withdrawn from PyPI only when each of its parts is pinned here
    needed += [row.replace(KERNEL, 'cadquery-ocp-proxy==') for row in needed if row.startswith(KERNEL)]
    more = [found.group(1) for line in lines if (found := re.match(r'#\s*optional:\s*(\S+)', line))]
    more = [f'{row}; extra == "full"' for row in more if not row.lower().startswith(NOT_IN_FULL)]
    # MuJoCo 3.10 is the last with ready-made files for Intel Macs
    more += [f'mujoco<3.11; {INTEL_MAC} and extra == "full"'] if any(row.startswith('mujoco') for row in more) else []
    return needed + more


def app_zip() -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(git('archive', '--format=tar', 'HEAD', '--', '.', *LEFT_OUT))) as tar, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zipped:
        for member in tar.getmembers():
            if member.isfile():
                zipped.writestr(member.name, tar.extractfile(member).read())
        dist = ROOT / 'ui' / 'dist'
        for path in sorted(dist.rglob('*')):
            if path.is_file():
                zipped.write(path, 'ui/dist/' + path.relative_to(dist).as_posix())
    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=ROOT / 'output' / 'package')
    args = parser.parse_args()
    if not (ROOT / 'ui' / 'dist' / 'index.html').is_file():
        raise SystemExit('Build the interface first: cd ui, npm ci, npm run build')
    version = json.loads((ROOT / 'ui' / 'package.json').read_text(encoding='utf-8'))['version']
    info = f'loom_cad-{version}.dist-info'
    metadata = ['Metadata-Version: 2.4', 'Name: loom-cad', f'Version: {version}', 'Summary: LOOM: parametric CAD written as text, in your browser',
                'License-Expression: Apache-2.0', 'License-File: LICENSE', 'License-File: NOTICE', 'Requires-Python: ==3.12.*', 'Provides-Extra: full', *(f'Requires-Dist: {row}' for row in requirements())]
    files = {
        'loom_app/__init__.py': b'',
        'loom_app/launcher.py': (ROOT / 'tools' / 'package' / 'launcher.py').read_bytes(),
        'loom_app/app.zip': app_zip(),
        f'{info}/METADATA': ('\n'.join(metadata) + '\n').encode(),
        f'{info}/WHEEL': b'Wheel-Version: 1.0\nGenerator: build_package\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
        f'{info}/entry_points.txt': b'[console_scripts]\nloom-cad = loom_app.launcher:main\n',
        f'{info}/licenses/LICENSE': (ROOT / 'LICENSE').read_bytes(),
        f'{info}/licenses/NOTICE': (ROOT / 'NOTICE').read_bytes(),
    }
    record = ''.join(f'{name},sha256={base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()},{len(data)}\n' for name, data in files.items())
    files[f'{info}/RECORD'] = (record + f'{info}/RECORD,,\n').encode()
    args.out.mkdir(parents=True, exist_ok=True)
    wheel = args.out / f'loom_cad-{version}-py3-none-any.whl'
    with zipfile.ZipFile(wheel, 'w', zipfile.ZIP_DEFLATED) as zipped:
        for name, data in files.items():
            zipped.writestr(name, data)
    print(f'{wheel}  {wheel.stat().st_size / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
