"""Write the bare-metre lengths of sketch statements in millimetres with the unit, as the sketch editor now does.

    python -m mtstudio.tooling.sketch_units [--write] [library root]

Only the fields the editor writes are changed (point u v, circle radius, ellipse half-axes), so a converted sketch is what the
editor would write for the same geometry. Each changed file is parsed again before it is saved (mt_written's rule: a writer reads
back what it wrote). Without --write it only reports what would change.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from mtstudio.language.path_scope import mt_files

NUMBER = r'(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)'
STATEMENTS = [
    (re.compile(r'"point (\w+) ' + NUMBER + ' ' + NUMBER + r'(\s+fixed)?"'), ('point', 2)),
    (re.compile(r'"circle (\w+) ([\w.]+) ' + NUMBER + '"'), ('circle', 1)),
    (re.compile(r'"ellipse (\w+) ([\w.]+) ' + NUMBER + ' ' + NUMBER + r'((?: -?\d*\.?\d+)?)"'), ('ellipse', 2)),
]


def millimetres(text: str) -> str:
    value = float(text) * 1000
    shown = f'{value:.6f}'.rstrip('0').rstrip('.')
    return (shown if shown not in {'', '-0'} else '0') + 'mm'


def convert(source: str) -> str:
    def point(m): return f'"point {m[1]} {millimetres(m[2])} {millimetres(m[3])}{m[4] or ""}"'
    def circle(m): return f'"circle {m[1]} {m[2]} {millimetres(m[3])}"'
    def ellipse(m): return f'"ellipse {m[1]} {m[2]} {millimetres(m[3])} {millimetres(m[4])}{m[5]}"'
    for (pattern, _), make in zip(STATEMENTS, (point, circle, ellipse)):
        source = pattern.sub(make, source)
    return source


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    write = '--write' in argv
    roots = [Path(arg) for arg in argv if not arg.startswith('--')] or [Path(__file__).resolve().parents[2] / 'model_library']
    from mtstudio.language.mt_descriptor import parse_descriptor
    changed = 0
    for root in roots:
        for path in sorted(mt_files(root)):
            source = path.read_text(encoding='utf-8')
            if '.entities' not in source:
                continue
            converted = convert(source)
            if converted == source:
                continue
            parse_descriptor(converted)   # refuse to save a file that no longer parses
            changed += 1
            print(('wrote ' if write else 'would change ') + str(path.relative_to(root)))
            if write:
                path.write_text(converted, encoding='utf-8', newline='')
    print(changed, 'files')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
