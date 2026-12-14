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


def clean_case(case) -> dict:
    """One load case, checked: what the solver needs and nothing else."""
    if not isinstance(case, dict):
        raise ValueError('A load case is an object.')
    supports, loads = [], []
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
        supports.append({'at': _point(row.get('at'), 'A support point'), 'dofs': [int(item) for item in dofs]})
    for row in case.get('loads') or []:
        if not isinstance(row, dict):
            raise ValueError('A load is an object with a point and a force.')
        force = _point(row.get('force') or [0, 0, 0], 'A force')
        moment = _point(row.get('moment') or [0, 0, 0], 'A moment')
        loads.append({'at': _point(row.get('at'), 'A load point'), 'force': force, 'moment': moment})
    if not supports:
        raise ValueError('A load case needs at least one support: without one the structure just moves.')
    segments, tolerance = case.get('segments', 4), case.get('tolerance', 0.02)
    if isinstance(segments, bool) or not isinstance(segments, int) or not 1 <= segments <= 24:
        raise ValueError('segments is a whole number from 1 to 24.')
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not 0 < tolerance <= 0.5:
        raise ValueError('tolerance is a distance in metres, above 0 and at most 0.5.')
    return {'supports': supports, 'loads': loads, 'gravity': bool(case.get('gravity', True)), 'segments': segments, 'tolerance': float(tolerance),
            'note': str(case.get('note') or '')[:300]}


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
