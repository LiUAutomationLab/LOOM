"""Mates checked again after the build (audit AS-002, 2026-12-08).

A Mate or a frame joint moves its part once, in dataflow order, so a later mate or move can silently undo it: mate5 turns the part that mate3 put on
its parent, or moves the parent out from under it. Until the mates are one solved set (MateSet), each mate leaves a record on the part it moved,
and after the build every shown part's records are measured against where the parent is now:

    mated: [{id, at, axis, target_at, target_axis, parent, pose, slides}]
      at, axis                 where the part's frame landed (world, metres): moved with the part by every later move (geometry_kernel._transformed)
      target_at, target_axis   the same point and axis on the parent, as the parent stood then (it does not move with the part)
      parent                   the parent's own build with its last rigid moves taken off (a short hash), to find the parent among the shown bodies
      pose                     those moves, as a 3 x 4 matrix: the parent's later moves are what its pose now adds to them
      open                     'line' or 'plane': a Mate of two round or two flat faces; a later mate may slide the part along the axis or over the
                               face, as long as the parent has not moved since (a parent moved out from under its part is still told)
      slides                   a slider or cylindrical joint: the part may slide along the axis, so only the distance from the axis line counts

A record whose parent is not among the shown bodies, or is shown more than once in different places (copies of one part), is not judged: a mate is
only reported when it is certainly broken. Mates with a relation other than coincident (parallel, point on plane ...) leave no record.
"""
from __future__ import annotations

import hashlib
import math

POINT_TOLERANCE = 1e-5     # metres: 0.01 mm
ANGLE_TOLERANCE = 1e-4     # radians: about 0.006 deg


def _rigid_base(solid):
    """(the build under the solid's last rigid moves, those moves as a gp_Trsf)."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.geometry_kernel import _trsf_of, spec_of
    total, spec = gp_Trsf(), spec_of(solid)
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        step = _trsf_of(spec)
        if abs(step.ScaleFactor() - 1.0) > 1e-12 or step.IsNegative():
            break
        total = total.Multiplied(step)
        spec = spec['base']
    return spec, total


def _key(spec):
    from mtstudio.kernel.geometry_kernel import canonical_build
    return hashlib.sha1(canonical_build(spec).encode('utf-8')).hexdigest()[:16]


def _rows(trsf):
    return [[trsf.Value(row, col) for col in range(1, 5)] for row in range(1, 4)]


def _trsf(rows):
    from OCP.gp import gp_Trsf
    trsf = gp_Trsf()
    trsf.SetValues(*[value for row in rows for value in row])
    return trsf


def stamp(result, raw, to_origin, to_axis, offset):
    """The mate's record added to the moved part `result` (op_mate): nothing without a parent solid or with a relation other than coincident."""
    parent = raw.get('parent')
    if not isinstance(parent, dict) or str(raw.get('relation') or 'coincident').strip('"') != 'coincident':
        return result
    try:
        base, pose = _rigid_base(parent)
        key = _key(base)
    except (ValueError, KeyError, TypeError):
        return result
    at = [to_origin[i] + offset * to_axis[i] for i in range(3)]
    record = {'at': at, 'axis': list(to_axis), 'target_at': list(at), 'target_axis': list(to_axis), 'parent': key, 'pose': _rows(pose),
              'slides': bool(raw.get('mateSlides')), **({'open': raw['mateFree']} if raw.get('mateFree') else {})}
    record['id'] = hashlib.sha1(repr((key, [round(v, 9) for v in at], [round(v, 9) for v in to_axis], len(result.get('mated') or []))).encode()).hexdigest()[:12]
    result['mated'] = [*(result.get('mated') or []), record]
    return result


def stamp_constrain(result, parent, part_side, target, kind, flip=False, distance=0.0):
    """A Constrain's record (audit AS-002 round 3): the part's picked entity where the solve put it (`part_side`, an entity of
    geometry_mechanism.entity, moved) and the parent's (`target`). Kinds that fix a place leave one: coincident and distance between flat faces (only the
    gap along the normal and the angle count: the part may slide over the face), flush likewise, concentric and axis-on-axis coincident (only the distance
    from the axis line and the angle: it may slide along and turn about it). Angle, parallel, tangent and the advanced kinds leave none."""
    if not isinstance(parent, dict) or not part_side or not target or part_side.get('d') is None or target.get('d') is None:
        return result
    ka, kb = part_side['kind'], target['kind']
    if ka == kb == 'plane' and kind in ('coincident', 'distance', 'flush'):
        facing = target['d'] if (kind == 'flush') != bool(flip) else [-v for v in target['d']]
        gap = distance if kind in ('distance', 'flush') else 0.0
        where, axis, free = [target['p'][i] + gap * target['d'][i] for i in range(3)], facing, 'plane'
    elif ka == kb == 'axis' and kind in ('coincident', 'concentric'):
        dot = sum(a * b for a, b in zip(part_side['d'], target['d']))
        where, axis, free = list(target['p']), list(target['d']) if dot >= 0 else [-v for v in target['d']], 'line'
    else:
        return result
    try:
        base, pose = _rigid_base(parent)
        key = _key(base)
    except (ValueError, KeyError, TypeError):
        return result
    record = {'at': list(part_side['p']), 'axis': list(part_side['d']), 'target_at': where, 'target_axis': list(axis), 'parent': key, 'pose': _rows(pose),
              'slides': free == 'line', 'free': free}
    record['id'] = hashlib.sha1(repr((key, [round(v, 9) for v in where], [round(v, 9) for v in axis], kind, len(result.get('mated') or []))).encode()).hexdigest()[:12]
    result['mated'] = [*(result.get('mated') or []), record]
    return result


def stamp_turn(result, parent, target):
    """Lock rotation on a concentric mate: the part may slide along the axis, and a later mate that turns it about the axis is told. The record holds a
    direction square to the axis, as it stands on the part and on the parent now."""
    if target.get('d') is None:
        return result
    from mtstudio.kernel.geometry_mechanism import _perpendicular, _unit
    try:
        base, pose = _rigid_base(parent)
        key = _key(base)
    except (ValueError, KeyError, TypeError):
        return result
    side = _unit(_perpendicular(target['d']))
    record = {'at': list(target['p']), 'axis': list(side), 'target_at': list(target['p']), 'target_axis': list(side), 'parent': key, 'pose': _rows(pose),
              'slides': True, 'free': 'turn'}
    record['id'] = hashlib.sha1(repr((key, 'turn', [round(v, 9) for v in side], len(result.get('mated') or []))).encode()).hexdigest()[:12]
    result['mated'] = [*(result.get('mated') or []), record]
    return result


def moved(records, trsf):
    """The records after the part is moved: its side (at, axis) moves, the parent's side stays."""
    from OCP.gp import gp_Pnt, gp_Vec
    out = []
    for record in records:
        p, v = gp_Pnt(*record['at']).Transformed(trsf), gp_Vec(*record['axis']).Transformed(trsf)
        out.append({**record, 'at': [p.X(), p.Y(), p.Z()], 'axis': [v.X(), v.Y(), v.Z()]})
    return out


def _residual(record, target_at, target_axis):
    """(distance in metres, angle in radians) between where the part's frame is and where the mate puts it."""
    axis = record['axis']
    dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(axis, target_axis)) / max(math.hypot(*axis) * math.hypot(*target_axis), 1e-15)))
    gap = [a - b for a, b in zip(record['at'], target_at)]
    if record.get('free') == 'turn':       # Lock rotation: only the way round counts
        return 0.0, math.acos(dot)
    if record.get('free') == 'plane':      # a Constrain face on a face: it may slide over the face, so only the gap along the normal counts
        return abs(sum(g * t for g, t in zip(gap, target_axis))) / max(math.hypot(*target_axis), 1e-15), math.acos(dot)
    if record.get('slides'):      # along the axis is the joint's own motion
        along = sum(g * t for g, t in zip(gap, target_axis)) / max(math.hypot(*target_axis), 1e-15)
        gap = [g - along * t / max(math.hypot(*target_axis), 1e-15) for g, t in zip(gap, target_axis)]
    return math.hypot(*gap), math.acos(dot)


def _still(trsf):
    """Whether a move is none at all."""
    return all(abs(value - (1.0 if row == col else 0.0)) < 1e-9 for row, values in enumerate(_rows(trsf)) for col, value in enumerate(values))


def _holds(record, since) -> bool:
    """Whether the mate holds on a parent moved by `since` from where it stood."""
    from OCP.gp import gp_Pnt, gp_Vec
    p, v = gp_Pnt(*record['target_at']).Transformed(since), gp_Vec(*record['target_axis']).Transformed(since)
    distance, angle = _residual(record, [p.X(), p.Y(), p.Z()], [v.X(), v.Y(), v.Z()])
    return distance <= POINT_TOLERANCE and angle <= ANGLE_TOLERANCE


def broken(meshes):
    """[(record id, distance m, angle rad)] for every mate record on a shown body that no longer holds (see the module docstring)."""
    from OCP.gp import gp_Pnt, gp_Vec
    marked = [mesh for mesh in meshes or [] if isinstance(mesh, dict) and mesh.get('mated')]
    if not marked:
        return []
    shown = {}
    for index, mesh in enumerate(meshes):
        if not isinstance(mesh, dict):
            continue
        try:      # a body drawn from another's mesh may have no `build` of its own
            base, pose = _rigid_base(mesh)
            shown.setdefault(_key(base), []).append((index, pose))
        except (ValueError, KeyError, TypeError):
            continue
    found = []
    for mesh in marked:
        own = next((index for index, item in enumerate(meshes) if item is mesh), None)
        for record in mesh['mated']:
            places = [pose for index, pose in shown.get(record['parent'], []) if index != own]
            if not places:
                continue
            same = _trsf(record['pose'])
            if len(places) > 1 and any(_holds(record, pose.Multiplied(same.Inverted())) for pose in places):
                continue      # a part alike the parent stands where the mate holds (a sub-assembly moved onto a part like its own): not certainly broken
            stood = [pose for pose in places if _still(pose.Multiplied(same.Inverted()))]
            if stood:      # one of several alike parts stands where the mate's parent stood: that is the one it is about
                places = stood
            poses = {tuple(round(value, 9) for row in _rows(pose) for value in row) for pose in places}
            if len(poses) != 1:
                continue      # the parent is shown in more than one place: which one the mate meant cannot be told
            since = places[0].Multiplied(_trsf(record['pose']).Inverted())
            p, v = gp_Pnt(*record['target_at']).Transformed(since), gp_Vec(*record['target_axis']).Transformed(since)
            if record.get('open') and _still(since):      # the parent stands where it stood: the part was moved by a later mate, in a way this one leaves open
                record = {**record, 'free': record['open'], 'slides': record['open'] == 'line'}
            distance, angle = _residual(record, [p.X(), p.Y(), p.Z()], [v.X(), v.Y(), v.Z()])
            if distance > POINT_TOLERANCE or angle > ANGLE_TOLERANCE:
                found.append((record['id'], distance, angle))
    return found


def broken_mate_warnings(meshes, trace):
    """The broken mates as `module: text` warnings, the form the Browser and the Problems list mark a module by. The module is the one whose own
    output carries the record as its newest (looked for in the build's trace only when a mate is broken)."""
    found = broken(meshes)
    if not found:
        return []
    owners = {}
    for row in trace or []:
        if not isinstance(row, dict):
            continue
        for value in (row.get('outputs') or {}).values():
            for solid in value if isinstance(value, list) else [value]:
                records = solid.get('mated') if isinstance(solid, dict) else None
                if records and isinstance(records[-1], dict):
                    path = str(row.get('instance_path') or '')
                    if '.' not in path:      # the file's own output: it names no step
                        continue
                    known = owners.get(records[-1].get('id'))
                    if known is None or path.count('.') < known.count('.'):
                        owners[records[-1].get('id')] = path
    out = []
    for identifier, distance, angle in found:
        name = owners.get(identifier, '').rsplit('.', 1)[-1]
        if not name:
            continue
        text = (f'{name}: no longer holds after the build: the part is {distance * 1000:.3g} mm'
                + (f' and {math.degrees(angle):.3g} deg' if angle > ANGLE_TOLERANCE else '')
                + ' away from where this mate put it on its parent (a later mate or move changed the part or the parent; Mate set solves them together)')
        if text not in out:
            out.append(text)
    return out


def is_fixed(solid) -> bool:
    return isinstance(solid, dict) and str((solid.get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true')


def held_where_fixed(part, moved_part):
    """A fixed part (a Component grounded) stays where it is: the part itself with a warning when a mate would have moved it, else None. It was
    marked fixed and moved all the same, and nothing was said."""
    if not is_fixed(part):
        return None
    from mtstudio.kernel.geometry_mechanism import moves_of
    before, after = moves_of(part)[0], moves_of(moved_part)[0]
    if all(abs(after.Value(i, j) - before.Value(i, j)) < 1e-9 for i in range(1, 4) for j in range(1, 5)):
        return None
    return {**part, 'warnings': [*(part.get('warnings') or []), 'this part is fixed, so the mate did not move it: free it, or mate the other part onto it']}


# ---------------------------------------------------------------- a mate that leaves the part inside its parent (hands-on HA-15, 2026-12-08)
# A Mate put a box over a cup (the box's top face onto the cup's side, the box turned round onto the cup's axis) and said nothing: the parts sat one
# inside the other. After a Mate the moved part is measured against its parent once, the same Common the Interference check uses, and an overlap
# is a warning on the mate. It is cheap where it does not matter: parts whose boxes do not meet are never cut. A thin overlap (a press fit, a
# rounding sliver) is not told: only more than OVERLAP_SHARE of the smaller part, and more than a cubic millimetre.
OVERLAP_SHARE = 0.005
OVERLAP_FLOOR = 1e-9       # m3: 1 mm3


def overlap_volume(part, parent):
    """The volume (m3) the moved part and its parent share, or 0.0 when they do not overlap (or it cannot be measured)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap, _has_solid, part_properties
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.kernel_options import tuned_boolean
    a, b = shape_of(part), shape_of(parent)
    if not _boxes_overlap(_box_of(a), _box_of(b), 0.0):
        return 0.0
    common = tuned_boolean(BRepAlgoAPI_Common, a, b)
    if not common.IsDone() or common.Shape().IsNull() or not _has_solid(common.Shape()):
        return 0.0
    volume = part_properties(common.Shape())[0]
    smaller = min(part_properties(a)[0], part_properties(b)[0])
    return volume if volume > max(OVERLAP_FLOOR, OVERLAP_SHARE * smaller) else 0.0


def overlap_note(result, parent, why=None):
    """`result` (the part a mate moved) with a warning when it overlaps `parent`; the warning stays on the mate's own output (it is not carried on)."""
    if not isinstance(result, dict) or not isinstance(parent, dict):
        return result
    try:
        volume = overlap_volume(result, parent)
    except Exception:      # noqa: BLE001 - a check never costs the mate its result
        return result
    if volume > 0.0:
        text = f'the part overlaps its parent by {volume * 1e9:,.0f} mm3 after this mate: ' + (
            why or 'check the faces picked, or turn Faces against each other (flip) over')
        result['warnings'] = [*(result.get('warnings') or []), text]
    return result
