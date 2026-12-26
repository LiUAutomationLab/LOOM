"""Load cases: where a structure is held and what it carries, kept with the project so a requirement can name one.

`<project>/harness/loadcases.json` holds `{"cases": {name: case}}`. A case is plain data in metres and newtons:

    {"supports": [{"at": [0, 0, 0], "fixity": "fixed"}, {"at": [1.2, 0, 0], "fixity": "roller_z"}],
     "loads":    [{"at": [0.6, 0, 0], "force": [0, 0, -1500]}],
     "gravity": true, "segments": 4, "tolerance": 0.02}

A point is anywhere on the structure: the nearest joint within `tolerance`, or a point along a member (the member is split there).
Fixity is a preset (fixed, pinned, roller_x, roller_y, roller_z) or `dofs`, six 0/1 flags for ux, uy, uz, rx, ry, rz.

This is the data a future `Support`, `Load` and `LoadCase` in the MT language would carry, written so that moving it into the language
later is a translation and not a redesign. It lives in the harness for now because adding language types is a change to the kernel
that other work depends on.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE = ('harness', 'loadcases.json')
FIXITY = {'fixed': (1, 1, 1, 1, 1, 1), 'pinned': (1, 1, 1, 0, 0, 0), 'roller_x': (0, 1, 1, 0, 0, 0), 'roller_y': (1, 0, 1, 0, 0, 0), 'roller_z': (1, 1, 0, 0, 0, 0)}
NAME = briefs.IDENTIFIER


def path_of(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


def _point(value, field: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3 or any(isinstance(item, bool) or not isinstance(item, (int, float)) or item != item or abs(item) == float('inf') for item in value):
        raise ValueError(f'{field} must be a point [x, y, z] in metres.')
    return [float(item) for item in value]


def _region(row: dict) -> dict:
    """For a solid part (Solid stress): the face a support or load is on, as its normal, and how far round the point it reaches, in metres.
    A frame ignores both."""
    out = {}
    if row.get('normal') is not None:
        normal = _point(row['normal'], 'A face normal')
        if not any(normal):
            raise ValueError('A face normal is a direction [x, y, z], not zero.')
        out['normal'] = normal
    if row.get('radius') is not None:
        radius = row['radius']
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not 0 < radius <= 10:
            raise ValueError('radius is a distance in metres, above 0 and at most 10.')
        out['radius'] = float(radius)
    return out


KEYS = {'supports', 'loads', 'line_loads', 'gravity', 'factor', 'combine', 'segments', 'tolerance', 'note'}


def clean_case(case) -> dict:
    """One load case, checked: what the solver needs and nothing else."""
    if not isinstance(case, dict):
        raise ValueError('A load case is an object.')
    unknown = sorted(set(case) - KEYS)
    if unknown:   # a load written under a wrong key must not be dropped without a word
        raise ValueError(f'A load case has no {", ".join(unknown)}; its keys are {", ".join(sorted(KEYS))}.')
    supports, loads, line_loads = [], [], []
    for row in case.get('supports') or []:
        if not isinstance(row, dict):
            raise ValueError('A support is an object with a point and a fixity.')
        dofs = row.get('dofs')
        if dofs is None:
            if row.get('fixity') not in FIXITY:
                raise ValueError(f'A support needs a fixity ({", ".join(FIXITY)}) or six dofs.')
            dofs = list(FIXITY[row['fixity']])
        if not isinstance(dofs, (list, tuple)) or len(dofs) != 6 or any(item not in (0, 1, True, False) for item in dofs):
            raise ValueError('dofs are six flags (0 or 1): ux, uy, uz, rx, ry, rz.')
        supports.append({'at': _point(row.get('at'), 'A support point'), 'dofs': [int(item) for item in dofs], **_region(row)})
    for row in case.get('line_loads') or []:   # a line load may be a row of "loads" with "along", or a row of "line_loads", as this gives it back
        if not isinstance(row, dict) or row.get('along') is None:
            raise ValueError('A line load runs "along" two points [[x, y, z], [x, y, z]], with "per_metre" [qx, qy, qz] in N/m.')
    for row in [*(case.get('loads') or []), *(case.get('line_loads') or [])]:
        if not isinstance(row, dict):
            raise ValueError('A load is an object with a point and a force.')
        if row.get('along') is not None:   # a line load on the members between two points, N/m in global axes (audit SIM-010)
            along = row['along']
            if not isinstance(along, (list, tuple)) or len(along) != 2:
                raise ValueError('A line load runs "along" two points [[x, y, z], [x, y, z]].')
            line_loads.append({'along': [_point(along[0], 'A line load start'), _point(along[1], 'A line load end')], 'per_metre': _point(row.get('per_metre') or [0, 0, 0], 'A line load (N/m)')})
            continue
        force = _point(row.get('force') or [0, 0, 0], 'A force')
        moment = _point(row.get('moment') or [0, 0, 0], 'A moment')
        loads.append({'at': _point(row.get('at'), 'A load point'), 'force': force, 'moment': moment, **_region(row)})
    combine = {}
    for name, value in (case.get('combine') or {}).items():   # a combination of other cases, each with its factor: {"dead": 1.35, "person": 1.5}
        if not isinstance(name, str) or isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
            raise ValueError('combine names other load cases, each with a factor from 0 to 100.')
        combine[name] = float(value)
    factor = case.get('factor', 1.0)
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not 0 <= factor <= 100:
        raise ValueError('factor is a number from 0 to 100 that multiplies every load of the case.')
    gravity = case.get('gravity', True)
    if not isinstance(gravity, bool) and (not isinstance(gravity, (int, float)) or not 0 <= gravity <= 100):
        raise ValueError('gravity is true, false, or a factor on self-weight from 0 to 100.')
    if not supports and not combine:
        raise ValueError('A load case needs at least one support: without one the structure just moves.')
    segments, tolerance = case.get('segments', 4), case.get('tolerance', 0.02)
    if isinstance(segments, bool) or not isinstance(segments, int) or not 1 <= segments <= 24:
        raise ValueError('segments is a whole number from 1 to 24.')
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not 0 < tolerance <= 0.5:
        raise ValueError('tolerance is a distance in metres, above 0 and at most 0.5.')
    return {'supports': supports, 'loads': loads, 'line_loads': line_loads, 'gravity': gravity if isinstance(gravity, bool) else float(gravity),
            'factor': float(factor), 'combine': combine, 'segments': segments, 'tolerance': float(tolerance), 'note': str(case.get('note') or '')[:300]}


def resolved(cases: dict, name: str, _seen=()) -> dict:
    """A case ready for the solver: its own factor applied, and a combination turned into one case (supports from its own rows, or else from
    the first case it combines; loads, line loads and self-weight summed with their factors). Older cases without the new keys still work."""
    if name not in cases:
        raise ValueError(f'There is no load case {name}.')
    if name in _seen:
        raise ValueError(f'The load case {name} combines itself.')
    case = cases[name]
    factor = float(case.get('factor', 1.0))
    own = case.get('gravity', True)
    combining = bool(case.get('combine'))
    if isinstance(own, bool):   # true/false: self-weight once (times the factor); in a combination it comes from the cases combined instead
        weight = 0.0 if combining else (factor if own else 0.0)
    else:   # a number is an explicit factor on self-weight, also in a combination
        weight = float(own)
    out = {**case, 'supports': list(case.get('supports') or []), 'combine': {}, 'factor': 1.0,
           'loads': [{**row, 'force': [v * factor for v in row['force']], 'moment': [v * factor for v in row['moment']]} for row in case.get('loads') or []],
           'line_loads': [{**row, 'per_metre': [v * factor for v in row['per_metre']]} for row in case.get('line_loads') or []]}
    for other, share in (case.get('combine') or {}).items():
        part = resolved(cases, other, (*_seen, name))
        if not out['supports']:
            out['supports'] = part['supports']
        out['loads'] += [{**row, 'force': [v * share for v in row['force']], 'moment': [v * share for v in row['moment']]} for row in part['loads']]
        out['line_loads'] += [{**row, 'per_metre': [v * share for v in row['per_metre']]} for row in part['line_loads']]
        weight += share * float(part['gravity'])
    out['gravity'] = weight
    return out


def read(root, project) -> dict:
    path = path_of(root, project)
    if not path.is_file():
        return {'cases': {}}
    data = json.loads(path.read_text(encoding='utf-8'))
    return {'cases': {name: clean_case(case) for name, case in (data.get('cases') or {}).items()}}


def save(root, project, name: str, case: dict) -> dict:
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError('A load case name is letters, digits and underscores, starting with a letter.')
    cases = read(root, project)['cases']
    cases[name] = clean_case(case)
    return _write(root, project, cases)


def remove(root, project, name: str) -> dict:
    cases = read(root, project)['cases']
    if name not in cases:
        raise ValueError(f'There is no load case {name}.')
    del cases[name]
    return _write(root, project, cases)


def _write(root, project, cases: dict) -> dict:
    path = path_of(root, project)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.loadcases-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump({'cases': cases}, stream, indent=2)
            stream.write('\n')
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise
    return {'cases': cases}
