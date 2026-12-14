"""Auto explode (audit AS-022 round 3, 2026-12-09): an exploded view written from the mates. Each part a mate places and the model shows gets an
ExplodeSolid that moves it along its mate's direction (the way the parent's picked face looks, or the joint's axis: off the face it sits on, out
of the hole it is in), `distance` mm, in steps: the part mated last comes off first, as it would be taken apart. Explode's Play button
(Manage > Exploded views) then runs the steps; the triad (Move, drag) moves any of them on (motion/part_drag.py, kind explode).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

NUMBER = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
PICK_WAY = re.compile(r'Pick\(\s*[^,]+,[^,]+,[^,]+,\s*(' + NUMBER + r')\s*,\s*(' + NUMBER + r')\s*,\s*(' + NUMBER + r')\s*[,)]')
OUTPUT = re.compile(r'\boutput\s+Solid\s+\w+\s+source\s+algorithm\.(\w+)\.(\w+)\s*;')


def mate_way(module: dict) -> list[float] | None:
    """The unit way a mate's part comes off: the parent pick's normal (toPoint), else the to-axis numbers (toNx ...), else None."""
    bindings = module.get('bindings') or {}
    found = PICK_WAY.search(str(bindings.get('toPoint') or ''))
    way = [float(v) for v in found.groups()] if found else None
    if way is None and all(key in bindings for key in ('toNx', 'toNy', 'toNz')):
        try:
            way = [float(str(bindings[key]).strip()) for key in ('toNx', 'toNy', 'toNz')]
        except ValueError:
            way = None
    length = math.sqrt(sum(v * v for v in way)) if way else 0.0
    return [v / length for v in way] if length > 1e-12 else None


def auto_explode(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_mates import is_mate
    distance = float(params.get('distance') or 50.0)
    if distance <= 0:
        raise ValueError('Give how far each part comes off (distance, mm, more than 0)')
    modules = {row['name']: row for row in sc.list_modules(source) if not row.get('suppressed')}
    section = next((row for row in sc.sections(source) if row['name'] == 'methodSignature'), None)
    shown = [(m[1], m[2]) for m in OUTPUT.finditer(source, section['open'], section['end'])] if section else []
    moving = []
    for name, port in shown:
        module = modules.get(name)
        if not module or not is_mate(module) or 'parent' not in (module.get('bindings') or {}):
            continue
        way = mate_way(module) or [0.0, 0.0, 1.0]
        moving.append((module.get('line') or 0, name, port, way))
    if not moving:
        raise ValueError('No shown part is placed by a mate with a parent: auto explode follows the mates')
    moving.sort()
    names, changed = [], source
    for order, (_, name, port, way) in enumerate(moving):
        step = len(moving) - order          # the part mated last comes off first
        bindings = {'solid': f'{name}.{port}', 'centre': 'Origin.O', 'direction': '"vector"', 'dx': f'{way[0]:.6g}', 'dy': f'{way[1]:.6g}',
                    'dz': f'{way[2]:.6g}', 'distance': f'{distance:g} mm', 'step': str(step)}
        changed, _, result = sc.insert_module(root, changed, {'class': 'Geometry.Assembly.ExplodeSolid', 'name': sc._free_name(changed, f'{name}_explode'),
                                                              'after': name, 'bindings': bindings})
        names.append(result['name'])
    return changed, f'Exploded {len(names)} parts along their mates, {distance:g} mm each, in {len(names)} steps ({", ".join(names)})', {'names': names}
