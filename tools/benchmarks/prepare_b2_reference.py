"""Prepare a verified official GH file and a local Rhino capture configuration."""
import argparse
import json
import shutil
from pathlib import Path
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from benchmark_b2_reference import REFERENCE, digest, read_json, write_json


def prepare(destination, *, definition=None, download=False):
    destination = Path(destination).resolve()
    adapter = read_json(REFERENCE / 'grasshopper_adapter.json')
    target = Path(definition).resolve() if definition else destination / 'source/Tutorial-2-5-3-Simple-truss.gh'
    if not target.exists():
        if not download:
            raise ValueError('Supply the official GH file or explicitly use --download')
        with urlopen(adapter['definition_url'], timeout=30) as response:
            data = response.read(adapter['definition_bytes'] + 1)
        import hashlib
        if len(data) != adapter['definition_bytes'] or hashlib.sha256(data).hexdigest() != adapter['definition_sha256']:
            raise ValueError('Official download changed; review it before updating the pinned reference')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if digest(target) != adapter['definition_sha256']:
        raise ValueError('Supplied GH definition does not match the pinned official definition')
    if target != destination / 'source/Tutorial-2-5-3-Simple-truss.gh':
        copied = destination / 'source/Tutorial-2-5-3-Simple-truss.gh'
        copied.parent.mkdir(parents=True, exist_ok=True)
        if copied.exists() and digest(copied) != adapter['definition_sha256']:
            raise ValueError('Capture package already contains a different definition')
        if not copied.exists():
            shutil.copyfile(target, copied)
    files = ['benchmark_b2_reference.py', 'tools/benchmarks/capture_b2_grasshopper.py',
             'tests/benchmarks/reference/b2/cases.json', 'tests/benchmarks/reference/b2/grasshopper_adapter.json']
    for relative in files:
        source, copied = ROOT / relative, destination / relative
        copied.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != copied.resolve():
            shutil.copyfile(source, copied)
    config = {'schema': 'mt-gh-b2-capture-config-v1', 'repository': '.',
              'definition': 'source/Tutorial-2-5-3-Simple-truss.gh',
              'cases': 'tests/benchmarks/reference/b2/cases.json', 'adapter': 'tests/benchmarks/reference/b2/grasshopper_adapter.json',
              'output': 'exports'}
    write_json(destination / 'capture-config.json', config)
    (destination / 'README.txt').write_text(
        'B2 actual Grasshopper capture\n\n'
        '1. Open Rhino 8 and Grasshopper. Use a NEW Rhino document in metres, with absolute tolerance 0.000001 m.\n'
        '2. In Rhino Python 3 ScriptEditor, run tools/benchmarks/capture_b2_grasshopper.py from this package.\n'
        '3. Select capture-config.json when prompted. Do not change model sliders or components by hand.\n'
        '4. The script solves the pinned official GH file for all three cases and writes exports/*.json.\n'
        '5. Return those three JSON files to the MT repository and run benchmark_b2_reference.py --import-gh <exports directory>.\n\n'
        'Existing GH exports are never overwritten. The host adapter is prepared but has not been verified in Rhino until a capture exists.\n'
        'No truss geometry is constructed by the exporter; all measured curves and joints come from the solved official GH document.\n', encoding='utf8')
    return destination / 'capture-config.json'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path, default=ROOT / 'output/grasshopper-reference')
    parser.add_argument('--definition', type=Path)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    print(prepare(args.destination, definition=args.definition, download=args.download))
