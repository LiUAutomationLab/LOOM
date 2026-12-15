"""Fastener fit checks: do the screws, bolts and nuts of a model fit what they are fitted to?

Each ISO fastener (a part whose Standard property names ISO 4762, 4017 or 4032) is found again from its solid: the axis of symmetry from its principal
moments of inertia, the head end from its centre of mass, the extent along the axis from its vertices. The checks, per fastener:

- clearance: a screw or bolt that overlaps a part it is not threaded into has no clearance hole (or one too small): fail.
- thread: a screw or bolt standing in a tapped hole must have the hole's thread (size and pitch): fail on a mismatch; fail when its tip runs
  past the depth of a blind thread (it bottoms out) or out of the part's far face; warn when it stands more than one diameter out of a
  thread tapped right through, and when it is held by less thread than its material needs (steel 1 d, cast iron and brass 1.25 d,
  aluminium and magnesium 1.5 d, plastics 2 d), counted from the face it goes in at.
- nut: a bolt through a nut must match its size and pitch and stand at least one pitch beyond the nut's far face; warn when it stops short or flush.
  It warns too when the next shorter standard length would still do.
- grip: a bolt's unthreaded shank must not run into its nut's threads: warn when it does. An ISO 4017 bolt is threaded up to the head, an ISO 4762 screw
  over its last 2 d + 12 mm.
- head: the head must stand on a part or a washer, and not inside a part it is threaded into (2026-12-13).
- length: a length that is not made as standard: warn.
- place: a nut or washer inside a part: fail. One that touches nothing: warn (2026-12-13, a nut in a plate made thicker passed every check).

Rows are CSV: part, check, status (ok, warn, fail), detail."""
from __future__ import annotations

import csv
import io
import math

FASTENERS = {'ISO 4762': 'screw', 'ISO 4017': 'bolt', 'ISO 4032': 'nut'}
WASHER = 'ISO 7089'
TOUCH = 2.5e-4      # two faces this close together touch: parts are often drawn a tenth of a millimetre apart


def _vertices(shape):
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    points = []
    explorer = TopExp_Explorer(shape, TopAbs_VERTEX)
    while explorer.More():
        p = BRep_Tool.Pnt_s(TopoDS.Vertex_s(explorer.Current())) if hasattr(TopoDS, 'Vertex_s') else BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
        points.append((p.X(), p.Y(), p.Z()))
        explorer.Next()
    return points


def locate(shape):
    """(axis unit vector pointing from the head to the tip, tip coordinate, head coordinate, centre) for a screw, bolt or nut, or None."""
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    principal = props.PrincipalProperties()
    moments = sorted(enumerate(principal.Moments()), key=lambda item: item[1])
    gaps = [abs(moments[1][1] - moments[0][1]), abs(moments[2][1] - moments[1][1])]
    unique = moments[0][0] if gaps[0] > gaps[1] else moments[2][0]   # the moment that differs from the other two is about the axis of symmetry
    axes = [principal.FirstAxisOfInertia(), principal.SecondAxisOfInertia(), principal.ThirdAxisOfInertia()]
    direction = axes[unique]
    axis = (direction.X(), direction.Y(), direction.Z())
    centre = props.CentreOfMass()
    centre = (centre.X(), centre.Y(), centre.Z())
    points = _vertices(shape)
    if not points:
        return None
    along = [sum((p[i] - centre[i]) * axis[i] for i in range(3)) for p in points]
    low, high = min(along), max(along)
    if abs(high) >= abs(low):   # the centre of mass sits nearer the head, so the tip is the farther end
        return axis, high, low, centre
    axis = tuple(-c for c in axis)
    return axis, -low, -high, centre


def _span(located):
    axis, tip, head, centre = located
    return tuple(sum(centre[i] * axis[i] for i in range(3)) + value for value in (head, tip))   # (head, tip) along the axis from world zero


def _project(shape, axis):
    """The lowest and highest coordinate a shape's vertices reach along an axis."""
    values = [sum(p[i] * axis[i] for i in range(3)) for p in _vertices(shape)]
    return min(values), max(values)


def _lateral(a, b, axis):
    """Distance between two centres across the axis."""
    delta = [x - y for x, y in zip(a, b)]
    along = sum(delta[i] * axis[i] for i in range(3))
    return math.sqrt(max(0.0, sum(d * d for d in delta) - along * along))


def _volume(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return abs(props.Mass())


def _boxes_touch(a, b, margin=1e-6):
    return all(a[i] - margin <= b[i + 3] and b[i] - margin <= a[i + 3] for i in range(3))


def _overlap(first, second):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    try:
        common = tuned_boolean(BRepAlgoAPI_Common, first, second)
        common.Build()
        return _volume(common.Shape()) if common.IsDone() else 0.0
    except Exception:
        return 0.0


def _tapped(mesh):
    """The tapped holes a part records: designations such as 'M6-6H' from its Holes property."""
    found = []
    for note in str((mesh.get('properties') or {}).get('Holes', '')).split(';'):
        note = note.strip()
        if 'tapped' in note:
            found.append(note.split()[0])
    return found


def _tap_depth(mesh):
    """The depth of a part's tapped thread in metres, from its Holes note ('M6-6H tapped (drill 4.92), 16 deep'), or None when the thread
    runs right through (or the note gives no depth)."""
    import re
    for note in str((mesh.get('properties') or {}).get('Holes', '')).split(';'):
        if 'tapped' in note:
            found = re.search(r'([0-9.]+)\s*deep', note)
            return float(found.group(1)) / 1000 if found else None
    return None


ENGAGEMENT = (('alumin', 1.5, 'aluminium'), ('magnes', 1.5, 'magnesium'), ('cast iron', 1.25, 'cast iron'), ('brass', 1.25, 'brass'),
              ('plastic', 2.0, 'plastic'), ('nylon', 2.0, 'plastic'), ('abs', 2.0, 'plastic'), ('pla', 2.0, 'plastic'))


def _engagement(mesh):
    """How much thread a steel screw needs in the host's material, in diameters, and the reason when it is more than one: steel 1 d,
    cast iron and brass 1.25 d, aluminium and magnesium 1.5 d, plastics 2 d (a material it cannot read counts as steel)."""
    material = str(mesh.get('material') or (mesh.get('properties') or {}).get('Material') or '').lower()
    for word, need, name in ENGAGEMENT:
        if word in material:
            return need, f' as {name} needs'
    return 1.0, ''


def _base(designation):
    return str(designation).split('-')[0]


def _diameter_pitch(designation):
    from mtstudio.kernel.geometry_thread import THREADS
    base = _base(designation)
    size, _, pitch = base.partition('x')
    return size, float(pitch) if pitch else THREADS[size][1]


def fastener_check(meshes):
    """CSV of the fit checks (see the module text), one row per check per fastener; a model with no ISO fasteners is refused."""
    from mtstudio.kernel.geometry_export import _shapes
    pairs, _ = _shapes(meshes)
    fasteners, washers = [], []
    for mesh, shape in pairs:
        props = mesh.get('properties') or {}
        if props.get('Standard') == WASHER:
            washers.append({'mesh': mesh, 'shape': shape, 'kind': 'washer', 'label': str(mesh.get('label') or mesh.get('output_port') or props.get('Part number') or 'washer')})
        kind = FASTENERS.get(str(props.get('Standard', '')))
        if kind and props.get('Thread'):
            located = locate(shape)
            if located:
                fasteners.append({'mesh': mesh, 'shape': shape, 'kind': kind, 'thread': props['Thread'], 'located': located, 'span': _span(located),
                                  'label': str(mesh.get('label') or mesh.get('output_port') or props.get('Part number') or kind)})
    if not fasteners and not washers:
        raise ValueError('The model has no ISO screws, bolts or nuts to check: add Threads > Screw, Bolt or Stack')
    others = [(mesh, shape) for mesh, shape in pairs if str((mesh.get('properties') or {}).get('Standard', '')) not in (*FASTENERS, WASHER)]
    rows = []
    for part in fasteners:
        if part['kind'] in ('screw', 'bolt'):
            rows += _check_bolt(part, others, fasteners, washers)
    rows += _check_seats([*(f for f in fasteners if f['kind'] == 'nut'), *washers], others)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'check', 'status', 'detail'])
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def _distance(first, second):
    from mtstudio.kernel.true_distance import distance as true_distance
    measure = true_distance(first, second)
    return measure.Value() if measure.IsDone() else math.inf


def _check_seats(hardware, others):
    """Where the nuts and washers stand: inside a part (the part was made thicker, or the hole moved) is a fault. One that touches no part, and no nut or
    washer that stands on one, clamps nothing. The bolt or rod it is on does not count. A model with no other parts has nothing to test."""
    parts = [(mesh, shape) for mesh, shape in others if not (mesh.get('properties') or {}).get('Thread')]
    if not parts:
        return []
    found = [_stands_on(part, parts) for part in hardware]
    standing = [bool(rows) or touched for rows, touched in found]
    waiting = [k for k, item in enumerate(standing) if item]
    while waiting:
        on = hardware[waiting.pop()]
        for k, part in enumerate(hardware):
            if not standing[k] and _boxes_touch(part['mesh'].get('bounds') or [0] * 6, on['mesh'].get('bounds') or [0] * 6, TOUCH) and _distance(part['shape'], on['shape']) <= TOUCH:
                standing[k] = True
                waiting.append(k)
    out = []
    for part, (rows, _), stands in zip(hardware, found, standing):
        out += rows or [[part['label'], 'place', 'ok', f"the {part['kind']} stands on a face"] if stands else
                        [part['label'], 'place', 'warn', f"the {part['kind']} stands on no part: it clamps nothing. Check the grip"]]
    return out


def _stands_on(part, parts):
    """(fail rows, whether it touches one of the parts) of one nut or washer."""
    rows, label = [], part['label']
    box, volume, touched = part['mesh'].get('bounds') or [0] * 6, _volume(part['shape']), False
    for mesh, shape in parts:
        if not _boxes_touch(box, mesh.get('bounds') or [0] * 6, TOUCH):
            continue
        touched = touched or _distance(part['shape'], shape) <= TOUCH
        common = _overlap(part['shape'], shape)
        if common > 0.005 * volume:
            rows.append([label, 'place', 'fail', f"the {part['kind']} is inside {mesh.get('label') or mesh.get('output_port') or 'a part'}: they overlap by {common * 1e9:.1f} mm3. "
                                                 'Check the grip, or the thickness of the parts it clamps'])
    return rows, touched


def _head_size(kind, size):
    """(radius, height) of a screw's round head or a bolt's hexagon (the circle inside it), in metres."""
    from mtstudio.kernel.geometry_hardware import BOLTS, SCREWS
    width, height = (BOLTS if kind == 'bolt' else SCREWS)[size][:2]
    return width / 2000, height / 1000


def _ring(part, radius, hole, low, high):
    """A round ring about a bolt's axis, from `low` to `high` measured from the top of the head towards the tip."""
    from mtstudio.kernel.geometry_hardware import _cylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    axis, _, head, centre = part['located']
    top = [c + head * a for c, a in zip(centre, axis)]
    ring = _cylinder(top, axis, low, high, radius)
    return _boolean_shape('difference', ring, _cylinder(top, axis, low - 1e-4, high + 1e-4, hole)) if hole else ring


def _check_bolt(part, others, fasteners, washers=()):
    from mtstudio.kernel.geometry_hardware import LENGTHS, is_standard_length, nearest_lengths, thread_length
    from mtstudio.kernel.geometry_thread import thread_spec
    rows = []
    label, axis = part['label'], part['located'][0]
    size, pitch = _diameter_pitch(part['thread'])
    d = thread_spec(size, pitch)['nominal'] / 1000
    box = part['mesh'].get('bounds') or [0] * 6
    volume = _volume(part['shape'])
    head, tip = part['span']
    head_radius, head_height = _head_size(part['kind'], size)
    length = abs(tip - head) - head_height                          # the nominal length: from under the head to the tip
    measured = round(length * 1000, 1)                              # from the drawn body: a modelled thread ends a few micrometres off
    if not is_standard_length(measured, size):
        rows.append([label, 'length', 'warn', f'{measured:g} mm is not a standard length: take {nearest_lengths(measured, size)}'])
    met = False                                                     # whether it goes through or into anything
    for mesh, shape in others:
        if not _boxes_touch(box, mesh.get('bounds') or [0] * 6):
            continue
        name = str(mesh.get('label') or mesh.get('output_port') or 'part')
        taps = _tapped(mesh)
        if taps:
            met = True
            inside = _overlap(_ring(part, head_radius, 0.0, 0.0, head_height), shape)
            if inside > 0.005 * volume:
                rows.append([label, 'head', 'fail', f'the head is inside {name}: they overlap by {inside * 1e9:.1f} mm3. Check which way the screw points'])
                continue
            host_size, host_pitch = _diameter_pitch(taps[0])
            if (host_size, host_pitch) != (size, pitch):
                rows.append([label, 'thread', 'fail', f"{part['thread']} screw in {name}'s {taps[0]} tapped hole: size or pitch does not match"])
                continue
            lo, hi = _extent_along(mesh['bounds'], axis, part['located'][3])
            way = 1.0 if tip > head else -1.0                       # the shank runs from the head toward the tip
            entry, far = (lo, hi) if way > 0 else (hi, lo)          # the host's face the screw goes in at, and its far face
            reach = (tip - entry) * way                             # how deep the tip goes into the host
            depth = _tap_depth(mesh)                                # the thread's depth from the entry face; None: tapped right through
            thread = min(reach, depth) if depth is not None else min(reach, (far - entry) * way)
            need, kind = _engagement(mesh)                          # thread a screw needs in this material, in diameters
            out = (tip - far) * way                                 # how far the tip stands out of the far face
            if depth is not None and reach > depth + 1e-4:
                rows.append([label, 'thread', 'fail', f'tip runs {(reach - depth) * 1000:.1f} mm past the {depth * 1000:g} mm thread in {name}: '
                                                      'the screw bottoms out and cannot be tightened; use a shorter screw or a deeper thread'])
            elif out > 1e-4 and (depth is not None or out > d):
                rows.append([label, 'thread', 'warn' if depth is None else 'fail', f"tip stands {out * 1000:.1f} mm out of {name}'s far face: use a shorter screw"])
            elif thread < need * d - 1e-6:
                rows.append([label, 'thread', 'warn', f'held by {max(0.0, thread) * 1000:.1f} mm of thread in {name}: less than {need:g} x d '
                                                      f'({need * d * 1000:g} mm){kind}'])
            else:
                rows.append([label, 'thread', 'ok', f"{part['thread']} threaded into {name}: {thread * 1000:.1f} mm of thread"
                                                    + (f' of a {depth * 1000:g} mm thread' if depth is not None else '')])
            continue
        met = True
        common = _overlap(part['shape'], shape)
        if common > 0.005 * volume:
            rows.append([label, 'clearance', 'fail', f'overlaps {name} by {common * 1e9:.0f} mm3: no clearance hole, or one too small for {size}'])
        else:
            rows.append([label, 'clearance', 'ok', f'clear of {name}'])
    for nut in (f for f in fasteners if f['kind'] == 'nut'):
        nut_axis = nut['located'][0]
        if abs(sum(a * b for a, b in zip(axis, nut_axis))) < 0.999 or _lateral(part['located'][3], nut['located'][3], axis) > d / 2:
            continue
        met = True
        nut_size, nut_pitch = _diameter_pitch(nut['thread'])
        if (nut_size, nut_pitch) != (size, pitch):
            rows.append([label, 'nut', 'fail', f"{part['thread']} bolt with a {nut['thread']} nut: size or pitch does not match"])
            continue
        n0, n1 = _project(nut['shape'], axis)
        far = n1 if tip > head else n0
        beyond = (tip - far) if tip > head else (far - tip)
        if beyond < pitch / 1000 - 1e-9:
            rows.append([label, 'nut', 'warn', f'tip stands {beyond * 1000:.1f} mm beyond the nut: needs at least one pitch ({pitch:g} mm)'])
        else:
            made = [item / 1000 for item in LENGTHS]
            enough = [item for item in made if item < length - 1e-6 and beyond - (length - item) >= 2 * pitch / 1000 - 1e-9]
            if enough:
                rows.append([label, 'nut', 'warn', f'tip stands {beyond * 1000:.1f} mm beyond the nut: longer than it needs, {min(enough) * 1000:g} mm is long enough'])
            else:
                rows.append([label, 'nut', 'ok', f'tip stands {beyond * 1000:.1f} mm beyond the nut'])
        threaded = thread_length(part['kind'], size, length)
        thread_start = tip - threaded if tip > head else tip + threaded
        near = n0 if tip > head else n1
        if (tip > head and near < thread_start - 1e-9) or (tip < head and near > thread_start + 1e-9):
            rows.append([label, 'grip', 'warn', f'the unthreaded shank runs into the nut: the thread starts {threaded * 1000:g} mm from the tip; use a longer thread or a shorter grip'])
        else:
            rows.append([label, 'grip', 'ok', 'the nut sits on the threaded part of the shank'])
    if met:                                                         # the thinnest ring under the head: does anything lie there?
        under = _ring(part, head_radius, 0.55 * d, head_height, head_height + TOUCH)
        seats = [(mesh, shape) for mesh, shape in (*others, *((w['mesh'], w['shape']) for w in washers)) if _boxes_touch(box, mesh.get('bounds') or [0] * 6, TOUCH)]
        if not any(_overlap(under, shape) > 0.02 * _volume(under) for _, shape in seats) and not any(row[1] == 'head' for row in rows):
            rows.append([label, 'head', 'warn', 'nothing lies under the head: it clamps nothing. Check which way the screw points and where it starts'])
    return rows or [[label, 'fit', 'ok', 'touches nothing to check']]


def _extent_along(box, axis, origin):
    """The range of coordinates along the axis (same zero as the span) that a part's bounding box covers."""
    values = []
    for x in (box[0], box[3]):
        for y in (box[1], box[4]):
            for z in (box[2], box[5]):
                values.append(x * axis[0] + y * axis[1] + z * axis[2])
    return min(values), max(values)
