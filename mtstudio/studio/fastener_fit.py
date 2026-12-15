"""What a fastener's panel fills in once its hole is clicked (hand test 2026-12-13, GAP-104, 106 and 107): the biggest screw the hole takes, and a length or
grip measured from the parts under its head. The rule is the one of Screws in holes (kernel/geometry_hole_fasteners.py): one size, one way to measure.

  fastener.fit  read {class, at, size?, head?, standOff?}: {size, length | grip, clamped, why}, as MT texts; `at` the pick text, `size` only when the
                user chose one. Nothing is filled for a click on something else than a hole: a shaft end, an edge."""
from __future__ import annotations

import re
from pathlib import Path

FASTENER = re.compile(r'Hardware\.(Fastener\w*|Iso(Screw|HexBolt|Nut|Washer|FastenerSeries|FastenerStack|ThreadedRod)|StandardPart|TurnedFastener\w*|Rivets)$')
PLACED = ('FastenerInHole', 'IsoScrew', 'IsoHexBolt', 'IsoNut', 'IsoWasher', 'IsoFastenerStack', 'IsoFastenerSeries')
CLICK = re.compile(r'Pick\(([^)"]*)')
NEAR = 0.002      # metres: how far a body's box may be from the click, or from the hole's line


def _click(text: str):
    found = CLICK.search(str(text or ''))
    if not found:
        return None
    values = []
    for part in found[1].split(',')[:3]:
        number = re.fullmatch(r'\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(mm|cm|m|in)?\s*', part)
        if not number:
            return None
        values.append(float(number[1]) * {'mm': 0.001, 'cm': 0.01, 'in': 0.0254}.get(number[2], 1.0))
    return values if len(values) == 3 else None


def _bodies(root, path, source) -> list[tuple[str, dict]]:
    """(what the file calls it, the body) of everything the file shows that is no fastener."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_commands import reference_of
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    wire = (result.get('geometry') or {}).get('wireframe') or result.get('wireframe') or {}
    rows, out = sc._rows(source), []
    for mesh in wire.get('meshes') or []:
        if not isinstance(mesh, dict) or not mesh.get('build'):
            continue
        try:
            name = reference_of(source, mesh['id'])
        except ValueError:
            continue
        if not FASTENER.search(str((rows.get(name.split('.')[0]) or {}).get('class') or '')):
            out.append((name, mesh))
    return out


def _on_line(bounds, at, way) -> bool:
    """Whether a line passes through a box, or close by."""
    low, high = float('-inf'), float('inf')
    for p, d, a, b in zip(at, way, bounds[:3], bounds[3:]):
        a, b = a - NEAR, b + NEAR
        if abs(d) < 1e-9:
            if not a <= p <= b:
                return False
            continue
        ends = sorted(((a - p) / d, (b - p) / d))
        low, high = max(low, ends[0]), min(high, ends[1])
    return low <= high


def fitted(root: Path, payload: dict) -> dict:
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel import geometry_hole_fasteners as rule
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    params = payload.get('params') or {}
    cls, point = str(params.get('class') or '').rsplit('.', 1)[-1], _click(params.get('at'))
    if cls not in PLACED or not point:
        return {}
    holes = lambda body: (body, holes_of(gc.shape_of_input(body, 'parts')))
    bodies = [(name, body, body.get('bounds') or [-1e9] * 3 + [1e9] * 3) for name, body in _bodies(root, str(payload.get('source_path') or ''), payload['source'])]
    near = [row for row in bodies if all(a - NEAR <= p <= b + NEAR for p, a, b in zip(point, row[2][:3], row[2][3:]))]
    centre = cls == 'IsoFastenerSeries'
    read = [holes(body) for _, body, _ in near]
    try:
        number, seed = rule.hole_at(read, point, centre)
    except ValueError:      # an edge or a shaft end was clicked: nothing to read
        return {}
    others = [row for row in bodies if not any(row is one for one in near) and _on_line(row[2], seed['at'], seed['axis'])]
    names, read = [row[0] for row in (*near, *others)], [*read, *(holes(body) for _, body, _ in others)]
    part = re.sub(r'\W', '', str(params.get('part') or '')) or {'IsoHexBolt': 'bolt', 'IsoNut': 'nut', 'IsoWasher': 'washer'}.get(cls, 'screw')
    stack, size = cls == 'IsoFastenerStack', re.sub(r'["\s]', '', str(params.get('size') or '')) or None
    stands_off = bool(re.search(r'[1-9]', str(params.get('standOff') or '')))      # something lies between the head and the hole clicked: the parts on top of it
    try:
        if stands_off and not stack:
            number, seed, point = _on_top(rule, read, number, seed, point)
        found = rule.fit(read, number, seed, point, size, 'hex head' if part == 'bolt' else 'socket head', whole=stack, sized_only=part in ('nut', 'washer'))
    except ValueError as error:
        return {'why': str(error)}
    out = {'size': f'"{found["size"]}"', 'bore': round(2000 * seed['radius'], 3), 'tapped': found['tapped']}
    if found.get('length'):
        out['length'] = f'{found["length"]:.6g} mm'
    if stack:
        out.update(grip=f'{found["grip"]:.6g} mm', clamped='[' + ', '.join(dict.fromkeys(names[index] for index in found['parts'])) + ']')
        if found['tapped']:
            return {'why': 'The last part is tapped, so the screw takes no nut: use Screws in holes'}
    return out


def _on_top(rule, read, number, seed, point):
    """The first hole of the joint at the end of the click, and a point on that end."""
    joint = rule._joint(rule._members(read, seed['at'], seed['axis']), seed)
    along = rule._dot([a - b for a, b in zip(point, seed['at'])], seed['axis'])
    row = joint[0] if along - seed['from'] < seed['to'] - along else joint[-1]
    return row['part'], row['hole'], rule._at(seed['at'], seed['axis'], row['low'] if row is joint[0] else row['high'])


READ_COMMANDS = {'fastener.fit': ('The size and length a fastener takes in the hole clicked, from the hole and the parts under its head', 'class, at: pick text, size?, part?, standOff?', fitted)}
EDIT_COMMANDS: dict = {}
