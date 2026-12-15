"""Strength checks by hand formulas: what the model's own sizes and the load give the formulas of mtstudio/physics/hand_checks.py.

  Ladder, StairFlight and Handrail check themselves under the loads of EN ISO 14122 (Specs/hand_check_loads.json) each time they are built.
  WeldStrength, BoltStrength, RivetStrength, BondStrength and PointStrength read a joint that is in the model and take the load as typed.

The rows stand on the first part under `strength`. A check that fails or misses a number is told with the model, as the limits of these tools are, and
strength_check lists every row (Weldments > Strength check, the shop check, table.read and the evaluator strength.hand_checks)."""
from __future__ import annotations

import csv
import io
import math
import re

from mtstudio.physics import hand_checks as hand

MM = 1000.0
COLUMNS = ('item', 'check', 'status', 'used_percent', 'load', 'stress', 'limit', 'formula', 'assumption', 'source', 'detail')
SAFETY = 1.5      # against yield, for ladders, stairs and rails: a value to start from, the rule names none


def _pack_value(name):
    """(value, its source as the user reads it)."""
    from mtstudio.kernel.geometry_specs import _pack
    found = _pack('hand_check_loads.json')[name]
    return float(found['value']), found['source'] if found['confirmed'] else 'Not confirmed: ' + found['source']


def _num(raw, key, default=0.0):
    from mtstudio.kernel.geometry_kernel import _num as number
    return number(raw.get(key) if raw.get(key) is not None else default, key, nonnegative=True)


def _factor(raw, key, default):
    value = _num(raw, key, default)
    if value < 1:
        raise ValueError(f'{key} is at least 1 (got {value:g})')
    return value


def _material_row(name):
    from mtstudio.kernel import materials
    try:
        return materials.get(str(name)) if str(name or '').strip() else {}
    except ValueError:
        return {}


def record(parts, rows):
    """The parts with the rows on the first one, and what fails or is missing told there."""
    if parts and rows:
        said = hand.said(rows)
        parts = [{**parts[0], 'strength': [*(parts[0].get('strength') or []), *rows], **({'warnings': [*(parts[0].get('warnings') or []), *said]} if said else {})}, *parts[1:]]
    return parts


def _checked(result, rows):
    used = hand.highest(rows)
    return {**result, 'members': record(result['members'], rows), **({} if used is None else {'utilisation': used})}


# ---------------------------------------------------------------- ladder, stair, rail
def _section(size):
    """The section of the table: area, second moments and section modulus in mm, with its height standing up."""
    from mtstudio.kernel.geometry_frame import section_outline
    from mtstudio.physics.beam import section_from_outline
    if size['profile'] == 'custom':
        outline = (size['outline'], size['holes'])
    else:
        outline = section_outline(size['profile'], size['width'], size['height'], size['wall'], size['flange'])
    made = section_from_outline('', outline)
    return {'area': made.area * 1e6, 'inertia': made.iy * 1e12, 'modulus': made.iy / made.cz * 1e9, 'weak': min(made.iy, made.iz) * 1e12}


def _stuff(raw):
    """(Young's modulus, yield strength, safety) in MPa of the material, or of what was typed."""
    found = _material_row(raw.get('material') or 'Steel')
    return 1000 * float(found.get('youngs_gpa') or 0.0), _num(raw, 'yieldStrength') or float(found.get('yield_mpa') or 0.0), _factor(raw, 'safetyFactor', SAFETY)


def check_ladder(raw, result, width, rung, side, free):
    """free: the greatest length of side rail between two fixings. Sizes in metres."""
    youngs, yields, factor = _stuff(raw)
    (force, source), (share, _), (along, along_source) = (_pack_value(name) for name in ('rung load', 'rung bend share', 'side rail load'))
    bar, rail = _section(rung), _section(side)
    rows = hand.beam_under_point('Rung', force, MM * width, bar['inertia'], bar['modulus'], youngs, yields, factor, MM * width / share, source)
    rows += hand.side_rail(along, rail['area'], rail['weak'], MM * free, youngs, yields, factor, along_source)
    return _checked(result, rows)


def check_stair(raw, result, width, depth, tread, run, deep, thick):
    """depth: of a tread; run: the longest flight, level; deep and thick: of a stringer. Sizes in metres."""
    youngs, yields, factor = _stuff(raw)
    (force, source), (wide, _), (off, _), (share, _), (most, _), (spread, spread_source) = (
        _pack_value(name) for name in ('tread load', 'wide tread', 'wide tread load from stringer', 'tread bend share', 'tread bend most', 'stair load'))
    span, plate, thin = MM * width, MM * depth, MM * tread
    two = span >= wide - 1e-6
    # two loads 600 mm from the stringers, or 600 mm from each other where that is worse
    away = min(max(off, (span - off) / 2), span / 2)
    more = ', the tread a flat plate that bends over its whole depth'
    rows = hand.beam_under_point('Tread', force, span, plate * thin ** 3 / 12, plate * thin ** 2 / 6, youngs, yields, factor, min(span / share, most), source, spots=2 if two else 1, distance=away, more=more)
    load = f'{spread / 1000:g} kN/m2 over the whole stair'
    rows.append(hand.beam_under_spread('Tread under a spread load', spread * 1e-6 * plate, span, plate * thin ** 2 / 6, yields, factor, load, spread_source, more))
    rows.append(hand.beam_under_spread('Stringer', spread * 1e-6 * (span / 2 + MM * thick), MM * run, MM * thick * (MM * deep) ** 2 / 6, yields, factor, load, spread_source,
                                       ' measured level, half the stair on each stringer, kept from tipping sideways by the treads'))
    return _checked(result, rows)


def check_rail(raw, result, spacing, height, tube):
    youngs, yields, factor = _stuff(raw)
    (per_metre, source), (most, _) = _pack_value('rail load'), _pack_value('rail bend most')
    bar = _section(tube)
    both = (bar['inertia'], bar['modulus'])
    return _checked(result, hand.guard_rail(per_metre, MM * spacing, MM * height, both, both, youngs, yields, factor, most, source))


# ---------------------------------------------------------------- joints
def _parts(raw):
    parts = [part for part in raw.get('joint') or [] if part is not None]
    if not parts:
        raise ValueError('Click the joint to check')
    return parts


def _read(part, key):
    """The number a property starts with, or 0."""
    found = re.match(r'\s*([0-9.]+)', str((part.get('properties') or {}).get(key) or ''))
    return float(found.group(1)) if found else 0.0


def _words(part, *keys):
    return ' '.join(str((part.get('properties') or {}).get(key) or '') for key in keys).lower()


def _loads(raw):
    return 1000 * _num(raw, 'shear'), 1000 * _num(raw, 'tension')


def _given(parts, rows):
    used = hand.highest(rows)
    return {'joint': record(parts, rows), 'passes': hand.passes(rows), **({} if used is None else {'utilisation': used})}


def op_weld_strength(raw):
    from mtstudio.kernel.geometry_frame import _bead_runs
    parts = _parts(raw)
    welds = [part for part in parts if _read(part, 'Weld size')]
    if not welds and not (_num(raw, 'leg') and _num(raw, 'length')):
        raise ValueError('The part clicked is not a weld: click a weld bead, or give the leg and the length')
    other = next((part for part in welds if _words(part, 'Weld type').strip()), None)
    if other is not None:
        return _given(parts, [hand.ask('Fillet weld, throat stress', f'this is a {_words(other, "Weld type").strip()} weld and the formula holds for fillet welds only')])
    leg, length = MM * _num(raw, 'leg'), MM * _num(raw, 'length')
    beads = [(leg or _read(part, 'Weld size'), run) for part in welds for run in _bead_runs(part['properties'])]
    if length:
        beads = [(leg or min(size for size, _ in beads), length)]
    return _given(parts, hand.fillet_weld(*_loads(raw), beads, _num(raw, 'strength'), _factor_of_welds(raw), _factor(raw, 'partialFactor', 1.25)))


def _factor_of_welds(raw):
    value = _num(raw, 'correlation', 1.0)
    if not 0.8 - 1e-9 <= value <= 1 + 1e-9:
        raise ValueError(f'correlation is 0.8 to 1 (got {value:g})')
    return value


def _plate(raw):
    """What bearing needs of the plate. Its ultimate strength is typed, or stands in the app's material."""
    return {'plate': MM * _num(raw, 'plateThickness'), 'plate_strength': _num(raw, 'plateStrength') or float(_material_row(raw.get('plateMaterial')).get('ultimate_mpa') or 0.0),
            'end': MM * _num(raw, 'edgeDistance'), 'side': MM * _num(raw, 'sideDistance'), 'pitch': MM * _num(raw, 'pitch'), 'factor': _factor(raw, 'partialFactor', 1.25)}


def _whole(raw, key, default, least=1):
    value = int(_num(raw, key, default))
    return value if value >= least else default


def op_bolt_strength(raw):
    from mtstudio.kernel.geometry_fasteners_check import _diameter_pitch
    from mtstudio.kernel.geometry_thread import thread_spec
    parts = _parts(raw)
    found = [part for part in parts if (part.get('properties') or {}).get('Thread') and 'nut' not in _words(part, 'Description') and 'iso 4032' not in _words(part, 'Standard')]
    size, count = str(raw.get('size') or '').strip(), _whole(raw, 'count', 0)
    if not found and not (size and count):
        raise ValueError('None of the parts clicked is a bolt or screw: click the bolts, or give the size and the count')
    kinds = {(_diameter_pitch(part['properties']['Thread']), str(part['properties'].get('Strength class') or '')) for part in found}
    if len(kinds) > 1 and not size:
        raise ValueError('The bolts are not all alike: check each kind on its own')
    (name, pitch), grade = next(iter(kinds)) if found and not size else ((size, 'coarse'), '')
    thread = thread_spec(name, pitch)
    grade = str(raw.get('grade') or '').strip() or next((str(part['properties'].get('Strength class') or '') for part in found), '')
    diameter = thread['nominal']
    rows = hand.bolts(*_loads(raw), count or len(found), grade, diameter, thread['stressArea'], hole=MM * _num(raw, 'hole') or _clearance(name, diameter),
                      planes=_whole(raw, 'shearPlanes', 1), threads=raw.get('threadInShear') is not False, **_plate(raw))
    return _given(parts, rows)


def _clearance(name, diameter):
    """The medium clearance hole of the Hole wizard's table, in mm."""
    from mtstudio.kernel.geometry_hardware import HOLES
    return float(HOLES[name][0]) if name in HOLES else diameter + 2


def op_rivet_strength(raw):
    from mtstudio.kernel.geometry_specs import _pack
    parts = _parts(raw)
    found = [part for part in parts if 'rivet' in _words(part, 'Description')]
    if not found:
        raise ValueError('None of the parts clicked is a rivet: click the rivets')
    kinds = {_words(part, 'Description').split(' x ')[0] for part in found}
    if len(kinds) > 1:
        raise ValueError('The rivets are not all alike: check each kind on its own')
    words = kinds.pop()
    kind, diameter = 'blind' if words.startswith('blind') else 'solid', float(words.split()[-1])
    hole = next((float(row['hole']) for row in _pack('rivets.json').values() if row.get('diameter') == diameter and (row.get('kind') == 'blind') == (kind == 'blind')), diameter)
    strength = _num(raw, 'strength') or float(_material_row(found[0].get('material')).get('ultimate_mpa') or 0.0)
    rows = hand.rivets(*_loads(raw), _whole(raw, 'count', 0) or len(found), kind, diameter, strength, shear_each=1000 * _num(raw, 'shearEach'), tension_each=1000 * _num(raw, 'tensionEach'),
                       hole=hole, planes=_whole(raw, 'shearPlanes', 1), **_plate(raw))
    return _given(parts, rows)


def op_bond_strength(raw):
    parts = _parts(raw)
    area = _num(raw, 'area') or sum(_read(part, 'Bond area') for part in parts)
    if not area:
        raise ValueError('The part clicked is not a bond layer: click one, or give the area of the bond')
    name = next((f'{word} joint' for word, has in (('Soldered', 'solder'), ('Brazed', 'braz'), ('Sealed', 'sealant')) if has in _words(parts[0], 'Name')), 'Glued joint')
    return _given(parts, hand.bond(*_loads(raw), area, _num(raw, 'shearStrength'), _num(raw, 'tensionStrength'), _factor(raw, 'safetyFactor', 3.0), name))


def op_point_strength(raw):
    parts = _parts(raw)
    if any('Sheets joined' not in (part.get('properties') or {}) for part in parts):
        raise ValueError('Click only spot welds or clinch points (Spot welds in the Weldments tab): one of the parts is something else.')
    name = 'Spot welds' if 'spot' in _words(parts[0], 'Weld type', 'Name', 'Description', 'Process') else 'Clinched joint'
    return _given(parts, hand.points(*_loads(raw), _whole(raw, 'count', 0) or len(parts), 1000 * _num(raw, 'shearEach'), 1000 * _num(raw, 'tensionEach'), _factor(raw, 'safetyFactor', 2.0), name))


# ---------------------------------------------------------------- the table
def checks_of(meshes):
    """[(part, row, how many parts alike)] of every strength check in the model; copies of one part are told once."""
    found = []
    for number, mesh in enumerate(meshes, 1):
        name = str(mesh.get('label') or mesh.get('output_port') or f'part {number}')
        for row in mesh.get('strength') or []:
            same = next((each for each in found if each[1] == row and each[0].split('[')[0] == name.split('[')[0]), None)
            if same:
                same[2] += 1
            else:
                found.append([name, row, 1])
    return found


def strength_check(meshes):
    """CSV: one row per formula. status is ok, fail, or warn for a check that misses a number."""
    found = checks_of(meshes)
    if not found:
        raise ValueError('The model has no strength checks: add a ladder, a stair or a handrail, or put Weld strength, Bolt strength, Rivet strength, Bond strength or Point strength on a joint')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(COLUMNS)
    for name, row, count in found:
        used = row['utilisation']
        words = row['note'] if used is None else f'{100 * used:.0f} % of what is allowed: {row["stress"]} against {row["limit"]}. {row["note"]}'
        writer.writerow([name + (f' ({count} alike)' if count > 1 else ''), row['check'], 'warn' if row['status'] == 'ask' else row['status'], '' if used is None else f'{100 * used:.1f}',
                         row['load'], row['stress'], row['limit'], row['formula'], row['assumption'], row['source'], words])
    return out.getvalue().encode('utf-8')
