"""The part spec: what a sketch, drawing or description says about a part, written down before anything is modelled.

Reading a drawing and modelling it are two different jobs. A model that does both at once misreads a size, builds the wrong part and
cannot tell, because nothing says what the part should be. So the agent first writes the spec: every feature as a profile on a
standard plane with its depth, every dimension it read and how sure it is, and the questions it could not answer. The harness then
checks the spec on its own, without the model:

- each profile is a real outline (three or more points, no crossing edges, some area), each depth has a length;
- the features, built here as plain prisms and cylinders, give one solid whose size matches the overall size the spec states;
- a cut removes something and an added feature touches the part;
- chained dimensions add up to the total they claim;
- every dimension marked unsure becomes a question for a person.

What comes out is the spec's own geometry (size, volume, bodies), so the finished model can be checked against the spec instead of
against an answer nobody gave: `requirements` turns it into brief requirements.

The spec is `<project>/harness/spec.json`, versioned with the project. Lengths are millimetres, angles degrees.

Features are the Studio's own operations, in building order:
- add / cut: a profile sketched on a plane, extruded over a depth [from, to] along the plane's normal (a cut may go "through"), or
  revolved about an axis in the sketch ("revolve": {"axis": [[a, b], [a, b]], "angle": 360}).
- hole: a drilled hole at a point, along a direction into the part, to a depth or through, with an optional counterbore or countersink.
- fillet / chamfer: rounds or bevels the edges nearest the points given.
- pattern: copies of earlier features, in a row (linear) or round an axis (circular).
- mirror: copies of earlier features, mirrored in a plane.
A plane is XY (a, b = x, y; normal z), XZ (a, b = x, z; normal y), YZ (a, b = y, z; normal x), or any plane:
{"origin": [x, y, z], "normal": [x, y, z], "u": [x, y, z]} where u is the sketch's a direction and b runs along normal x u. A sloped
face, or a boss on it, is a sketch on such a plane. An outline is a list of points [a, b]; an arc to the next point is
{"to": [a, b], "centre": [a, b], "ccw": true} (counter-clockwise seen with a to the right and b up; false is clockwise; left out, the
short way round, which a half circle does not have).
"""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import hashlib
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs

SCHEMA = 1
SPEC_PATH = ('harness', 'spec.json')
PLANES = {'XY': ((0, 1), 2), 'XZ': ((0, 2), 1), 'YZ': ((1, 2), 0)}   # the two axes a, b are drawn along, and the depth axis
KINDS = ('add', 'cut', 'hole', 'fillet', 'chamfer', 'pattern', 'mirror', 'op')
STANDARD = {'XY': ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 'XZ': ((1, 0, 0), (0, 0, 1), (0, 1, 0)), 'YZ': ((0, 1, 0), (0, 0, 1), (1, 0, 0))}   # u, v, normal
CONFIDENCE = ('sure', 'unsure')
MAX_FEATURES, MAX_POINTS, MAX_DIMENSIONS = 40, 200, 200
FACE_SNAP = 5.0   # mm: how far a face_at point may be from the face it names
SIZE_TOLERANCE = 0.05   # mm: what the overall size may differ from the features before it is reported
ARC_TOLERANCE = 0.01   # mm: how far an arc's two ends may differ from one radius (within it the centre is made exact)
VOLUME_TOLERANCE = 0.002   # the finished model's volume may differ from the spec's by this fraction


class SpecError(ValueError):
    """A spec that cannot be read: the message names the first thing that is wrong."""


def why(error: Exception, cap: int = 300) -> str:
    """An error as its kind and its message ("DescriptorError: Sketch: ..."), so a failed build says what the kernel or library refused.
    The kind alone when there is no message (Open CASCADE's own errors often have none)."""
    text = ' '.join(str(error).split())
    return f'{type(error).__name__}: {text[:cap]}' if text else type(error).__name__


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


# ---- reading and cleaning ------------------------------------------------------------------------------------------------------

def _sent(value) -> str:
    """The value as the model sent it, short, for an error: without it the model repeated the same mistake every round (2026-12-11)."""
    if value is None:
        return 'it is missing'
    text = json.dumps(value, ensure_ascii=False, default=str)
    return 'you sent ' + (text if len(text) <= 120 else text[:117] + '...')


def _number(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(str(value).replace('mm', '').strip())
        except (TypeError, ValueError):
            raise SpecError(f'{where} is a number of millimetres, not {value!r}.') from None
    if not math.isfinite(value):
        raise SpecError(f'{where} is not a finite number.')
    return float(value)


def _pair(value, where: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise SpecError(f'{where} is two numbers [a, b]; {_sent(value)}.')
    return [_number(value[0], where + ' a'), _number(value[1], where + ' b')]


def _outline(rows, where: str) -> list:
    if not isinstance(rows, list) or len(rows) < 3:
        raise SpecError(f'{where}: an outline has three or more points.')
    if len(rows) > MAX_POINTS:
        raise SpecError(f'{where}: an outline has at most {MAX_POINTS} points.')
    out = []
    for number, row in enumerate(rows, 1):
        if isinstance(row, dict):
            if 'to' not in row or 'centre' not in row:
                raise SpecError(f'{where} point {number}: an arc is {{"to": [a, b], "centre": [a, b]}}.')
            if 'ccw' in row and not isinstance(row['ccw'], bool):
                raise SpecError(f'{where} point {number}: ccw is true (counter-clockwise) or false (clockwise).')
            out.append({'to': _pair(row['to'], f'{where} point {number} to'), 'centre': _pair(row['centre'], f'{where} point {number} centre'), **({'ccw': row['ccw']} if 'ccw' in row else {})})
        else:
            out.append(_pair(row, f'{where} point {number}'))
    if isinstance(out[0], dict):
        raise SpecError(f'{where}: the outline starts with a point, not an arc.')
    return _without_repeats(out)


def _end(row) -> list:
    return row['to'] if isinstance(row, dict) else row


def _without_repeats(out: list) -> list:
    """An outline closes by itself, from its last point back to its first. Models often repeat the first point at the end, or a point
    twice in a row: each repeat is an edge of no length, which Open CASCADE rejects (create bench, phase 0: four of the six specs that
    passed the check and did not build). A repeated point is dropped; a closing arc that ends on the first point becomes the edge into it."""
    same = lambda a, b: math.dist(a, b) < 1e-4
    rows = [out[0]]
    for row in out[1:]:
        if not isinstance(row, dict) and same(row, _end(rows[-1])):
            continue                       # the same point twice in a row
        rows.append(row)
    if len(rows) > 2 and same(_end(rows[-1]), rows[0]):
        last = rows.pop()
        if isinstance(last, dict):         # the outline closes with an arc onto its first point: that arc is the edge into the first point
            rows = [last, *rows[1:]]
            plain = next((index for index, row in enumerate(rows) if not isinstance(row, dict)), None)
            if plain is None:
                return out                 # arcs only: left as written, and the build says if it fails
            rows = rows[plain:] + rows[:plain]
    if len(rows) < 3:
        return out                         # the area check says what is wrong
    return _exact_arcs(rows)


def _exact_arcs(rows: list) -> list:
    """An arc's ends a few thousandths of a millimetre off its radius pass the check (0.01 mm), but the sketch solver holds every point
    fixed and cannot meet both ends on one circle (phase 0: 1.5 and 1.15, 0.002 and 0.006 mm). Within the check's tolerance the centre is
    moved onto the line halfway between the two ends, so both are exactly on the circle and every builder gets the same arc."""
    out = list(rows)
    for index, row in enumerate(out):
        if not isinstance(row, dict):
            continue
        start, end, centre = _end(out[index - 1]), row['to'], row['centre']
        if abs(math.dist(start, centre) - math.dist(end, centre)) > ARC_TOLERANCE or math.dist(start, end) < 1e-9:
            continue                        # far off: the check reports it; no chord: nothing to do
        mid = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        chord = math.dist(start, end)
        normal = (-(end[1] - start[1]) / chord, (end[0] - start[0]) / chord)
        along = (centre[0] - mid[0]) * normal[0] + (centre[1] - mid[1]) * normal[1]
        out[index] = {**row, 'centre': [mid[0] + along * normal[0], mid[1] + along * normal[1]]}
    return out


def _profile(row, where: str) -> dict:
    if not isinstance(row, dict):
        raise SpecError(f'{where}: the profile is {{"outline": [...]}} or {{"circle": {{"centre": [a, b], "diameter": d}}}}.')
    if 'circle' in row:
        circle = row['circle'] if isinstance(row['circle'], dict) else {}
        diameter = _number(circle.get('diameter', 2 * _number(circle.get('radius', 0), where + ' radius') if 'radius' in circle else None), where + ' diameter')
        if diameter <= 0:
            raise SpecError(f'{where}: a circle has a diameter above zero.')
        return {'circle': {'centre': _pair(circle.get('centre'), where + ' centre'), 'diameter': diameter}}
    return {'outline': _outline(row.get('outline'), where)}


def _triple(value, where: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise SpecError(f'{where} is a point or direction, three numbers [x, y, z]; {_sent(value)}.')
    return [_number(value[i], f'{where} {"xyz"[i]}') for i in range(3)]


def _unit(value, where: str) -> list[float]:
    vector = _triple(value, where)
    length = math.sqrt(sum(v * v for v in vector))
    if length < 1e-9:
        raise SpecError(f'{where} is a direction: it cannot be [0, 0, 0].')
    return [round(v / length, 12) for v in vector]   # rounded: a cleaned spec cleans to itself


def _cross(a, b) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _plane(value, where: str):
    """XY, XZ, YZ, or {"origin", "normal", "u"}: kept as given (a name or the cleaned object)."""
    if isinstance(value, str) and value.upper() in STANDARD:
        return value.upper()
    if not isinstance(value, dict):
        raise SpecError(f'{where}: plane is XY, XZ, YZ, {{"face_at": [x, y, z]}} (the flat face of the part through that point), or '
                        '{"origin": [x, y, z], "normal": [x, y, z], "u": [x, y, z]} for any other plane.')
    if value.get('face_at') is not None:
        return {'face_at': _triple(value['face_at'], where + ' face_at')}
    normal = _unit(value.get('normal'), where + ' plane normal')
    if value.get('u') is not None:
        u = _triple(value['u'], where + ' plane u')
        dot = sum(a * b for a, b in zip(u, normal))
        u = [a - dot * b for a, b in zip(u, normal)]   # only the part across the normal counts
        if math.sqrt(sum(v * v for v in u)) < 1e-9:
            raise SpecError(f'{where}: the plane\'s u lies along its normal; u is a direction in the plane.')
        u = _unit(u, where + ' plane u')
    else:   # a direction across the normal, nearest x (or y when the normal is along x)
        seed = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
        dot = sum(a * b for a, b in zip(seed, normal))
        u = _unit([a - dot * b for a, b in zip(seed, normal)], where + ' plane u')
    return {'origin': _triple(value.get('origin', [0, 0, 0]), where + ' plane origin'), 'normal': normal, 'u': u}


def frame(plane) -> tuple:
    """(origin, u, v, normal) of a plane: a sketch point (a, b) at depth d is origin + a u + b v + d normal."""
    if isinstance(plane, dict) and 'face_at' in plane:
        raise SpecError('A plane on a face is resolved on the part first.')
    if isinstance(plane, str):
        u, v, n = STANDARD[plane]
        return (0.0, 0.0, 0.0), u, v, n
    return tuple(plane['origin']), tuple(plane['u']), tuple(_cross(plane['normal'], plane['u'])), tuple(plane['normal'])


def _depth(row, where: str) -> list[float]:
    depth = _pair(row.get('depth'), where + ' depth')
    if abs(depth[1] - depth[0]) < 1e-6:
        raise SpecError(f'{where}: the depth runs from one value to another ([from, to] along the plane normal).')
    return sorted(depth)


def _ids(row, where: str) -> list[str]:
    names = row.get('of') or row.get('features')
    if not isinstance(names, list) or not names:
        raise SpecError(f'{where}: "of" lists the ids of the earlier features to copy.')
    return [str(name)[:40] for name in names][:20]


def _count(value, where: str) -> int:
    count = int(_number(value, where + ' count'))
    if not 2 <= count <= 100:
        raise SpecError(f'{where}: count is 2 to 100, the original included.')
    return count


def _feature(row, number: int) -> dict:
    if not isinstance(row, dict):
        raise SpecError(f'Feature {number} is an object.')
    name = str(row.get('id') or f'F{number}').strip()[:40]
    where = f'Feature {name}'
    kind = row.get('kind', 'add')
    if kind not in KINDS:
        raise SpecError(f'{where}: kind is one of {", ".join(KINDS)}.')
    base = {'id': name, 'kind': kind, 'note': str(row.get('note') or '')[:300]}
    if kind == 'op':   # any class of the Studio's library; its inputs are checked against the class when the spec is built
        name_of = str(row.get('class') or '').strip()
        if not re.fullmatch(r'[A-Za-z_][\w.]*', name_of):
            raise SpecError(f'{where}: an op names a class of the library, such as "ShellSolid" or "Geometry.Operations.ShellSolid".')
        inputs = row.get('inputs') if row.get('inputs') is not None else {}
        if not isinstance(inputs, dict) or len(json.dumps(inputs)) > 8000:
            raise SpecError(f'{where}: inputs is an object of input name to value, as the class names them.')
        result = row.get('result') or ''
        if result not in ('', 'replace', 'add', 'cut'):
            raise SpecError(f'{where}: result is replace (the op changes the part), add or cut (the op makes a solid to join or remove).')
        return {**base, 'class': name_of, 'inputs': inputs, 'result': result}
    if kind in ('add', 'cut'):
        out = {**base, 'plane': _plane(row.get('plane', ''), where), 'profile': _profile(row.get('profile'), where)}
        if row.get('revolve') is not None:
            spin = row['revolve'] if isinstance(row['revolve'], dict) else {}
            axis = spin.get('axis')
            if not isinstance(axis, list) or len(axis) != 2:
                raise SpecError(f'{where}: revolve is {{"axis": [[a, b], [a, b]], "angle": 360}}: two points of the axis in the sketch.')
            axis = [_pair(axis[0], where + ' axis start'), _pair(axis[1], where + ' axis end')]
            if math.dist(*axis) < 1e-6:
                raise SpecError(f'{where}: the revolve axis needs two different points.')
            angle = _number(spin.get('angle', 360), where + ' angle')
            if not 0 < angle <= 360:
                raise SpecError(f'{where}: the revolve angle is above 0 and at most 360 degrees.')
            return {**out, 'revolve': {'axis': axis, 'angle': angle}}
        if kind == 'cut' and row.get('through'):
            return {**out, 'through': True}
        return {**out, 'depth': _depth(row, where)}
    if kind == 'hole':
        diameter = _number(row.get('diameter'), where + ' diameter')
        if diameter <= 0:
            raise SpecError(f'{where}: a hole has a diameter above zero.')
        out = {**base, 'at': _triple(row.get('at'), where + ' at'), 'direction': _unit(row.get('direction'), where + ' direction'), 'diameter': diameter}
        if row.get('through'):
            out['through'] = True
        else:
            depth = _number(row.get('depth'), where + ' depth')
            if depth <= 0:
                raise SpecError(f'{where}: a hole has a depth above zero, or "through": true.')
            out['depth'] = depth
        if isinstance(row.get('counterbore'), dict):
            bore = {'diameter': _number(row['counterbore'].get('diameter'), where + ' counterbore diameter'), 'depth': _number(row['counterbore'].get('depth'), where + ' counterbore depth')}
            if bore['diameter'] <= diameter or bore['depth'] <= 0:
                raise SpecError(f'{where}: a counterbore is wider than the hole and has a depth above zero.')
            out['counterbore'] = bore
        if isinstance(row.get('countersink'), dict):
            sink = {'diameter': _number(row['countersink'].get('diameter'), where + ' countersink diameter'), 'angle': _number(row['countersink'].get('angle', 90), where + ' countersink angle')}
            if sink['diameter'] <= diameter or not 0 < sink['angle'] < 180:
                raise SpecError(f'{where}: a countersink is wider than the hole, with an angle between 0 and 180 degrees.')
            out['countersink'] = sink
        return out
    if kind in ('fillet', 'chamfer'):
        size = _number(row.get('radius', row.get('distance', row.get('size'))), where + (' radius' if kind == 'fillet' else ' distance'))
        if size <= 0:
            raise SpecError(f'{where}: the {"radius" if kind == "fillet" else "distance"} is above zero.')
        edges = row.get('edges')
        if not isinstance(edges, list) or not edges:
            raise SpecError(f'{where}: "edges" lists a point [x, y, z] on each edge to {"round" if kind == "fillet" else "bevel"}.')
        return {**base, 'size': size, 'edges': [_triple(point, f'{where} edge {index}') for index, point in enumerate(edges[:40], 1)]}
    if kind == 'pattern':
        out = {**base, 'of': _ids(row, where)}
        if isinstance(row.get('linear'), dict):
            line = row['linear']
            return {**out, 'linear': {'direction': _unit(line.get('direction'), where + ' direction'), 'spacing': _number(line.get('spacing'), where + ' spacing'), 'count': _count(line.get('count'), where)}}
        if isinstance(row.get('circular'), dict):
            ring = row['circular']
            angle = _number(ring.get('angle', 360), where + ' angle')
            if not 0 < angle <= 360:
                raise SpecError(f'{where}: the angle the copies spread over is above 0 and at most 360 degrees.')
            return {**out, 'circular': {'centre': _triple(ring.get('centre', [0, 0, 0]), where + ' centre'), 'axis': _unit(ring.get('axis'), where + ' axis'), 'count': _count(ring.get('count'), where), 'angle': angle}}
        raise SpecError(f'{where}: a pattern is "linear": {{"direction", "spacing", "count"}} or "circular": {{"centre", "axis", "count", "angle"}}.')
    mirror = row.get('plane') if isinstance(row.get('plane'), dict) else {'point': row.get('point', [0, 0, 0]), 'normal': row.get('normal')}   # as written, or as cleaned before
    return {**base, 'of': _ids(row, where), 'point': _triple(mirror.get('point', mirror.get('origin', [0, 0, 0])), where + ' plane point'), 'normal': _unit(mirror.get('normal'), where + ' plane normal')}


def _dimension(row, number: int) -> dict:
    if not isinstance(row, dict):
        raise SpecError(f'Dimension {number} is an object.')
    confidence = row.get('confidence', 'sure')
    if confidence not in CONFIDENCE:
        raise SpecError(f'Dimension {number}: confidence is sure or unsure.')
    return {'id': str(row.get('id') or f'D{number}')[:24], 'name': str(row.get('name') or '')[:120], 'value': _number(row.get('value'), f'Dimension {number} value'),
            'unit': str(row.get('unit') or 'mm')[:8], 'view': str(row.get('view') or '')[:40], 'confidence': confidence, 'note': str(row.get('note') or '')[:200],
            **({'along': along} if (along := str(row.get('along') or '').strip().lower()) in ('x', 'y', 'z') else {})}   # the axis it measures along


PART_VIEW = re.compile(r'detail|scale|enlarg|section|close', re.I)


def whole_view(view: dict) -> bool:
    """Whether a view shows the whole part at full size, so its width and height are the part's. A detail, a scaled or enlarged view
    or a section shows part of it: Detail A (4:1) of Problem 1.13 was ticked as "40 vs 120.46" on the card (2026-12-11)."""
    return not PART_VIEW.search(str(view.get('name') or ''))


def _view(row, number: int) -> dict:
    if not isinstance(row, dict):
        raise SpecError(f'View {number} is an object.')
    axes = str(row.get('axes', '')).upper()
    if axes not in PLANES:
        raise SpecError(f'View {number}: axes is XY (top), XZ (front) or YZ (side): the two axes its width and height run along.')
    width, height = _number(row.get('width'), f'View {number} width'), _number(row.get('height'), f'View {number} height')
    if width <= 0 or height <= 0:
        raise SpecError(f'View {number}: its width and height are above zero.')
    return {'name': str(row.get('name') or axes)[:40], 'axes': axes, 'width': width, 'height': height}


# A drawing that is not to scale, in the sheet's or the person's words. "Do not scale drawing" is another thing: never measure the paper.
NOT_TO_SCALE = re.compile(r"\bn\.?\s?t\.?\s?s\b|\bnot\s+(?:drawn\s+|made\s+)?(?:to|in)\s+scale\b|\b(?:isn['’]?t|wasn['’]?t)\s+(?:drawn\s+)?(?:to|in)\s+scale\b"
                          r"|\bout\s+of\s+scale\b|\bscale\s*:?\s*none\b", re.I)


def clean(spec) -> dict:
    """The spec, checked for shape and tidied. Geometry is checked by `check`."""
    if not isinstance(spec, dict):
        raise SpecError('A spec is an object with overall, features and dimensions.')
    features = spec.get('features') or []
    if not isinstance(features, list) or not features:
        raise SpecError('A spec has at least one feature.')
    if len(features) > MAX_FEATURES:
        raise SpecError(f'A spec has at most {MAX_FEATURES} features.')
    dimensions = spec.get('dimensions') or []
    if not isinstance(dimensions, list) or len(dimensions) > MAX_DIMENSIONS:
        raise SpecError(f'dimensions is a list of at most {MAX_DIMENSIONS}.')
    overall = spec.get('overall')
    if overall is not None:
        if not isinstance(overall, dict) or not all(axis in overall for axis in 'xyz'):
            raise SpecError('overall is {"x": ..., "y": ..., "z": ...}: the size of the finished part along each axis.')
        overall = {axis: _number(overall[axis], f'overall {axis}') for axis in 'xyz'}
        if min(overall.values()) <= 0:
            raise SpecError('Each overall size is above zero.')
    views = spec.get('views') or []
    if not isinstance(views, list) or len(views) > 12:
        raise SpecError('views is a list of at most 12.')
    stated = spec.get('stated') or {}
    if not isinstance(stated, dict):
        raise SpecError('stated is {"volume_mm3": ...}: a volume the drawing itself gives.')
    stated = {'volume_mm3': _number(stated['volume_mm3'], 'stated volume')} if stated.get('volume_mm3') not in (None, '') else {}
    cleaned = [_feature(row, number) for number, row in enumerate(features, 1)]
    if cleaned[0]['kind'] not in ('add', 'op'):
        raise SpecError('The first feature adds material: there is nothing to cut yet.')
    names = [row['id'] for row in cleaned]
    if len(set(names)) != len(names):
        raise SpecError('Each feature has its own id.')
    for index, row in enumerate(cleaned):
        for name in row.get('of') or []:
            earlier = next((other for other in cleaned[:index] if other['id'] == name), None)
            if earlier is None:
                raise SpecError(f'Feature {row["id"]} copies {name}, which is not an earlier feature.')
            if earlier['kind'] not in ('add', 'cut', 'hole'):
                raise SpecError(f'Feature {row["id"]} copies {name}: only add, cut and hole features are copied.')
    chains = []
    for number, row in enumerate(spec.get('chains') or [], 1):
        if not isinstance(row, dict) or not isinstance(row.get('parts'), list) or 'total' not in row:
            raise SpecError(f'Chain {number} is {{"parts": [dimension ids], "total": dimension id}}.')
        chains.append({'parts': [str(part) for part in row['parts']], 'total': str(row['total'])})
    return {'schema': SCHEMA, 'title': str(spec.get('title') or '')[:120], 'units': 'mm', 'origin': str(spec.get('origin') or '')[:300],
            'sources': [str(row)[:300] for row in (spec.get('sources') or [])][:8], 'overall': overall, 'views': [_view(row, number) for number, row in enumerate(views, 1)],
            'stated': stated, **({'not_to_scale': str(spec['not_to_scale'])[:120]} if NOT_TO_SCALE.search(str(spec.get('not_to_scale') or '')) else {}),
            'features': cleaned,
            'dimensions': [_dimension(row, number) for number, row in enumerate(dimensions, 1)], 'chains': chains,
            'notes': [str(row)[:300] for row in (spec.get('notes') or [])][:20], 'questions': [str(row)[:300] for row in (spec.get('questions') or [])][:20],
            'assumptions': [str(row)[:300] for row in (spec.get('assumptions') or [])][:20], 'updated': now(),
            **({'accepted': {'by': str(spec['accepted'].get('by', ''))[:80], 'at': str(spec['accepted'].get('at', ''))[:40],
                             **({'open_issues': [str(row)[:300] for row in spec['accepted']['open_issues']][:20]} if isinstance(spec['accepted'].get('open_issues'), list) else {})}}
               if isinstance(spec.get('accepted'), dict) else {})}


# ---- the outline on its own ----------------------------------------------------------------------------------------------------

def _sweep(start, end, centre, ccw=None) -> float:
    """The signed angle from start to end round centre: counter-clockwise positive. None is the short way."""
    a0, a1 = math.atan2(start[1] - centre[1], start[0] - centre[0]), math.atan2(end[1] - centre[1], end[0] - centre[0])
    if ccw is None:
        return (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    turn = (a1 - a0) % (2 * math.pi)
    return (turn or 2 * math.pi) if ccw else turn - 2 * math.pi if turn else -2 * math.pi


def _arc_mid(start, end, centre, ccw=None):
    """The point halfway along the arc from start to end round centre."""
    radius = math.dist(start, centre)
    middle = math.atan2(start[1] - centre[1], start[0] - centre[0]) + _sweep(start, end, centre, ccw) / 2
    return [centre[0] + radius * math.cos(middle), centre[1] + radius * math.sin(middle)]


def _segments(outline: list) -> list:
    """The outline as segments: ('line', p, q) or ('arc', p, q, mid)."""
    points, out = [outline[0]], []
    for row in outline[1:]:
        points.append(row)
    for index, row in enumerate(points):
        nxt = points[(index + 1) % len(points)]
        start = row['to'] if isinstance(row, dict) else row
        if isinstance(nxt, dict):
            out.append(('arc', start, nxt['to'], _arc_mid(start, nxt['to'], nxt['centre'], nxt.get('ccw')), nxt['centre'], nxt.get('ccw')))
        else:
            out.append(('line', start, nxt))
    return out


def _polyline(outline: list, per_arc: int = 16) -> list:
    """Points along the outline, arcs as short chords: for the area and the crossing test."""
    out = []
    for segment in _segments(outline):
        if segment[0] == 'line':
            out.append(segment[1])
        else:
            _, start, end, mid, centre, ccw = segment
            radius = math.dist(start, centre)
            a0, sweep = math.atan2(start[1] - centre[1], start[0] - centre[0]), _sweep(start, end, centre, ccw)
            for step in range(per_arc):
                angle = a0 + sweep * step / per_arc
                out.append([centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle)])
    return out


def _area(points: list) -> float:
    return abs(sum(points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1] for i in range(len(points)))) / 2


def _crossing(points: list) -> tuple | None:
    """The first two edges of the closed polyline that cross (not at a shared corner), as their 1-based numbers."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    count = len(points)
    edges = [(points[i], points[(i + 1) % count]) for i in range(count)]
    for i in range(count):
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue   # the first and last edge share the start point
            (p1, p2), (q1, q2) = edges[i], edges[j]
            d1, d2, d3, d4 = side(q1, q2, p1), side(q1, q2, p2), side(p1, p2, q1), side(p1, p2, q2)
            if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)):
                return i + 1, j + 1
    return None


# ---- the spec's own geometry ---------------------------------------------------------------------------------------------------

def _point3(plane, a: float, b: float, depth: float):
    from OCP.gp import gp_Pnt
    origin, u, v, n = frame(plane)
    return gp_Pnt(*[origin[i] + a * u[i] + b * v[i] + depth * n[i] for i in range(3)])


def _face(feature: dict, depth: float):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
    from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir
    plane = feature['plane']
    profile = feature['profile']
    if 'circle' in profile:
        normal = frame(plane)[3]
        centre = profile['circle']['centre']
        circle = gp_Circ(gp_Ax2(_point3(plane, centre[0], centre[1], depth), gp_Dir(*normal)), profile['circle']['diameter'] / 2)
        wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
        return BRepBuilderAPI_MakeFace(wire).Face()
    builder = BRepBuilderAPI_MakeWire()
    for segment in _segments(profile['outline']):
        if segment[0] == 'line':
            p, q = _point3(plane, *segment[1], depth), _point3(plane, *segment[2], depth)
            if p.Distance(q) < 1e-9:
                continue
            builder.Add(BRepBuilderAPI_MakeEdge(GC_MakeSegment(p, q).Value()).Edge())
        else:
            _, start, end, mid, _, _ = segment
            builder.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(_point3(plane, *start, depth), _point3(plane, *mid, depth), _point3(plane, *end, depth)).Value()).Edge())
    if not builder.IsDone():
        raise SpecError(f'Feature {feature["id"]}: its outline does not join up into one closed loop.')
    face = BRepBuilderAPI_MakeFace(builder.Wire())
    if not face.IsDone():
        raise SpecError(f'Feature {feature["id"]}: its outline does not make a flat face.')
    return face.Face()


def _prism(feature: dict, low: float, high: float):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    normal = frame(feature['plane'])[3]
    return BRepPrimAPI_MakePrism(_face(feature, low), gp_Vec(*[c * (high - low) for c in normal])).Shape()


def _revolved(feature: dict):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir
    start, end = feature['revolve']['axis']
    p, q = _point3(feature['plane'], *start, 0.0), _point3(feature['plane'], *end, 0.0)
    axis = gp_Ax1(p, gp_Dir(q.X() - p.X(), q.Y() - p.Y(), q.Z() - p.Z()))
    return BRepPrimAPI_MakeRevol(_face(feature, 0.0), axis, math.radians(feature['revolve']['angle'])).Shape()


def reach(shape, origin, direction) -> tuple[float, float]:
    """How far the shape runs along a direction from a point, both ways: for cuts and holes that go through all."""
    span = _measure(shape)
    corners = [[(span['min'], span['max'])[k >> i & 1][i] for i in range(3)] for k in range(8)]
    along = [sum((corner[i] - origin[i]) * direction[i] for i in range(3)) for corner in corners]
    return min(along) - 1.0, max(along) + 1.0


def _cylinder(start, direction, radius: float, length: float):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*direction)), radius, length).Shape()


def hole_parts(feature: dict, shape) -> list[tuple]:
    """The solids a hole removes, as (kind, start, direction, length, radius_start, radius_end): the drill, a counterbore, a countersink."""
    at, direction, radius = feature['at'], feature['direction'], feature['diameter'] / 2
    back = 0.01   # start a hair outside the face, so the cut opens cleanly
    start = [at[i] - back * direction[i] for i in range(3)]
    length = (reach(shape, at, direction)[1] if feature.get('through') else feature['depth']) + back
    parts = [('cylinder', start, direction, length, radius, radius)]
    if feature.get('counterbore'):
        parts.append(('cylinder', start, direction, feature['counterbore']['depth'] + back, feature['counterbore']['diameter'] / 2, feature['counterbore']['diameter'] / 2))
    if feature.get('countersink'):
        outer = feature['countersink']['diameter'] / 2
        deep = (outer - radius) / math.tan(math.radians(feature['countersink']['angle'] / 2))
        parts.append(('cone', at, direction, deep, outer, radius))
    return parts


def _hole_tool(feature: dict, shape):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    tool = None
    for kind, start, direction, length, r0, r1 in hole_parts(feature, shape):
        piece = _cylinder(start, direction, r0, length) if kind == 'cylinder' else BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*start), gp_Dir(*direction)), r0, r1, length).Shape()
        tool = piece if tool is None else tuned_boolean(BRepAlgoAPI_Fuse, tool, piece).Shape()
    return tool


def _edges(feature: dict, shape) -> list:
    """The edge nearest each of the feature's points; refused when a point is not on an edge of the part."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopoDS import TopoDS
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    edges, explorer = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edges.append(TopoDS.Edge(explorer.Current()))
        explorer.Next()
    chosen = []
    for point in feature['edges']:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        distance, nearest = min(((true_distance(vertex, edge).Value(), index) for index, edge in enumerate(edges)), default=(math.inf, -1))
        if distance > 0.5:
            raise SpecError(f'Feature {feature["id"]}: no edge of the part passes within 0.5 mm of {point} (the nearest is {distance:.3g} mm away). '
                            'Give a point on each edge, such as its midpoint.')
        if not any(edges[nearest].IsSame(edge) for edge in chosen):
            chosen.append(edges[nearest])
    return chosen


def _rounded(feature: dict, shape):
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
    maker = BRepFilletAPI_MakeFillet(shape) if feature['kind'] == 'fillet' else BRepFilletAPI_MakeChamfer(shape)
    for edge in _edges(feature, shape):
        maker.Add(feature['size'], edge)
    maker.Build()
    if not maker.IsDone():
        raise SpecError(f'Feature {feature["id"]}: the {feature["kind"]} of {feature["size"]:g} mm does not fit those edges (too big for the faces beside them?).')
    return maker.Shape()


def copies(feature: dict) -> list:
    """The transforms of a pattern (each copy after the original) or a mirror, as gp_Trsf."""
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    out = []
    if feature['kind'] == 'mirror':
        move = gp_Trsf()
        move.SetMirror(gp_Ax2(gp_Pnt(*feature['point']), gp_Dir(*feature['normal'])))
        return [move]
    if 'linear' in feature:
        line = feature['linear']
        for index in range(1, line['count']):
            move = gp_Trsf()
            move.SetTranslation(gp_Vec(*[c * line['spacing'] * index for c in line['direction']]))
            out.append(move)
        return out
    ring = feature['circular']
    step = ring['angle'] / ring['count'] if ring['angle'] >= 360 - 1e-9 else ring['angle'] / (ring['count'] - 1)
    for index in range(1, ring['count']):
        move = gp_Trsf()
        move.SetRotation(gp_Ax1(gp_Pnt(*ring['centre']), gp_Dir(*ring['axis'])), math.radians(step * index))
        out.append(move)
    return out


def _measure(shape) -> dict:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from mtstudio.kernel.geometry_mesh import body_count
    from mtstudio.kernel.occ_compat import bbox_limits
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = list(bbox_limits(box))
    return {'volume_mm3': props.Mass(), 'min': limits[:3], 'max': limits[3:], 'size': [limits[3 + i] - limits[i] for i in range(3)], 'bodies': body_count(shape) or _solids(shape)}


def _solids(shape) -> int:
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID
    explorer, count = TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def face_plane(shape, point, where: str) -> dict:
    """The plane of the part's flat face through (or nearest) a point, with the axes the Studio's PlaneFromFace gives it: the normal points
    out of the part; u is level (world z crossed with the normal; +x on a face looking straight up or down) and v = normal x u; the
    origin is the point, moved onto the face."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    explorer, best = TopExp_Explorer(shape, TopAbs_FACE), None
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        distance = true_distance(vertex, face).Value()
        if best is None or distance < best[0]:
            best = (distance, face)
        explorer.Next()
    if best is None or best[0] > FACE_SNAP:   # a point read off a drawing is near the face, not on it: the nearest face within a few mm is taken
        raise SpecError(f'{where}: no face of the part passes within {FACE_SNAP:g} mm of {point}' + (f' (the nearest is {best[0]:.3g} mm away)' if best else '') + '. Give a point on the face.')
    surface = BRepAdaptor_Surface(best[1])
    if surface.GetType() != GeomAbs_Plane:
        raise SpecError(f'{where}: the face at {point} is curved; a sketch sits on a flat face.')
    axis = surface.Plane().Axis()
    normal = [axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()]
    if best[1].Orientation() == TopAbs_REVERSED:
        normal = [-c for c in normal]
    location = axis.Location()
    offset = sum((point[i] - (location.X(), location.Y(), location.Z())[i]) * normal[i] for i in range(3))
    origin = [point[i] - offset * normal[i] for i in range(3)]
    level = _cross([0.0, 0.0, 1.0], normal)
    size = math.sqrt(sum(c * c for c in level))
    u = [c / size for c in level] if size > 1e-9 else [1.0, 0.0, 0.0]
    return {'origin': [round(c, 9) for c in origin], 'normal': [round(c, 12) for c in normal], 'u': [round(c, 12) for c in u]}


def _nearest_face_text(shape, solid) -> str:
    """Where a feature that floats or misses is, against the part: the gap and the nearest point of the part."""
    try:
        from mtstudio.kernel.true_distance import distance as true_distance
        measure = true_distance(solid, shape)
        if not measure.IsDone():
            return ''
        on_part = measure.PointOnShape2(1)
        return f' It is {measure.Value():.3g} mm from the part; the nearest point of the part is [{on_part.X():.4g}, {on_part.Y():.4g}, {on_part.Z():.4g}].'
    except Exception:
        return ''


def build(spec: dict, *, keep: bool = False) -> dict:
    """The spec's features as one shape, step by step: the volume after each feature, the final size, volume and body count.
    Raises SpecError on a profile the kernel cannot make. With `keep`, the shape itself too ('shape', millimetres; never stored)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse, BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    shape, steps, span, tools, resolved = None, [], None, {}, {}

    def apply(current, solid, kind):
        if current is None:
            return solid
        return tuned_boolean(BRepAlgoAPI_Fuse, current, solid).Shape() if kind == 'add' else tuned_boolean(BRepAlgoAPI_Cut, current, solid).Shape()
    for feature in spec['features']:
        if shape is None and feature['kind'] != 'add':
            raise SpecError(f'Feature {feature["id"]}: the first feature adds material; there is nothing to {feature["kind"]} yet.')
        if isinstance(feature.get('plane'), dict) and 'face_at' in feature['plane']:
            if shape is None:
                raise SpecError(f'Feature {feature["id"]}: a sketch on a face needs a part to have the face; the first feature is on a plane.')
            resolved[feature['id']] = face_plane(shape, feature['plane']['face_at'], f'Feature {feature["id"]}')
            feature = {**feature, 'plane': resolved[feature['id']]}
        try:   # name the feature the kernel refused, so the model knows which one to read again
            before = _measure(shape)['volume_mm3'] if shape is not None else 0.0
            previous, kind, made = shape, feature['kind'], None
            near = ""
            if kind in ('add', 'cut'):
                if feature.get('revolve'):
                    solid = _revolved(feature)
                else:
                    origin, _, _, normal = frame(feature['plane'])
                    low, high = reach(shape, origin, normal) if feature.get('through') else feature['depth']
                    solid = _prism(feature, low, high)
                tools[feature['id']] = (solid, kind)
                made = solid
                shape = apply(shape, solid, kind)
            elif kind == 'hole':
                solid = _hole_tool(feature, shape)
                tools[feature['id']] = (solid, 'cut')
                made = solid
                shape = apply(shape, solid, 'cut')
            elif kind in ('fillet', 'chamfer'):
                shape = _rounded(feature, shape)
            else:   # pattern, mirror: copies of earlier features' solids, added or cut as the originals were
                for move in copies(feature):
                    for name in feature['of']:
                        solid, how = tools[name]
                        shape = apply(shape, moved_shape(solid, move), how)
            after = _measure(shape)
            if made is not None and previous is not None and (after['bodies'] > 1 or abs(after['volume_mm3'] - before) < 1e-6):
                near = _nearest_face_text(previous, made)
        except SpecError:
            raise
        except Exception as error:
            raise SpecError(f'Feature {feature["id"]}: the kernel could not make it ({why(error)}). Check that its outline goes once round '
                            'without doubling back along an edge, that its plane and depth are right, and that it reaches the part.') from None
        steps.append({'feature': feature['id'], 'kind': feature['kind'], 'volume_mm3': round(after['volume_mm3'], 3), 'change_mm3': round(after['volume_mm3'] - before, 3), 'bodies': after['bodies'],
                      **({'where': near} if near else {})})
        span = after
    return {'volume_mm3': round(span['volume_mm3'], 3), 'size': [round(v, 4) for v in span['size']], 'min': [round(v, 4) for v in span['min']],
            'max': [round(v, 4) for v in span['max']], 'bodies': span['bodies'], 'steps': steps, 'resolved': resolved, **({'shape': shape} if keep else {})}


# ---- every size read off the drawing is on the part ------------------------------------------------------------------------------
# The features can agree with each other and with the overall box and still be the wrong part: in the human test of 2026-12-11 the
# reader took a hole's height (16) for the base height (30) and every check passed. The sizes it listed in "dimensions" were read off
# the drawing on their own, so each one must show on the solid: as the gap between two parallel faces (or a face and a hole's centre
# line, or two centre lines), or as a hole's or round's diameter or radius. One that shows nowhere was misread, or its feature was.

DIMENSION_MATCH = 0.05   # mm
# construction and reference sizes are no gap between faces either: the circle a pattern's tips or valleys lie on (Problem 1.13's
# Ø125 and Ø40, 2026-12-11) was reported missing from the part and sent the reader back to the drawing twice for nothing
NOT_A_LENGTH = re.compile(r'angle|chamfer|thread|pitch|taper|draft|°|deg|construction|reference|\bref\b|imaginary|virtual|'
                          r'circle through|lies? on|bolt circle|\bpcd\b', re.I)


def part_sizes(shape) -> tuple[dict, set]:
    """({face direction: the offsets of the flat faces and centre lines across it}, {the diameters and radii of round faces},
    {edge lengths and distances between parallel centre lines} (slanted_sizes)), mm."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    def key(vector):   # one direction for a face and the face opposite it
        values = [round(c, 4) + 0.0 for c in vector]
        first = next((c for c in values if abs(c) > 1e-6), 1.0)
        return tuple(-c if first < 0 else c for c in values)
    levels, rounds, axes = {}, set(), []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        surface = BRepAdaptor_Surface(TopoDS.Face(explorer.Current()))
        if surface.GetType() == GeomAbs_Plane:
            axis = surface.Plane().Axis()
            way = key([axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()])
            spot = axis.Location()
            levels.setdefault(way, set()).add(round(way[0] * spot.X() + way[1] * spot.Y() + way[2] * spot.Z(), 4))
        elif surface.GetType() == GeomAbs_Cylinder:
            cylinder = surface.Cylinder()
            rounds.update({round(2 * cylinder.Radius(), 4), round(cylinder.Radius(), 4)})
            axis = cylinder.Axis()
            axes.append(([axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()], axis.Location()))
        explorer.Next()
    for way in list(levels):   # a hole's centre line is a level across every face direction it lies square to
        for direction, spot in axes:
            if abs(sum(a * b for a, b in zip(way, direction))) < 1e-6:
                levels[way].add(round(way[0] * spot.X() + way[1] * spot.Y() + way[2] * spot.Z(), 4))
    return levels, rounds, slanted_sizes(shape, axes)


def slanted_sizes(shape, axes) -> set:
    """Sizes that are not a gap along a face's normal: the length of each straight edge (a sloped face's 36 mm side) and the distance
    between two parallel centre lines (two bosses 15 mm apart along a slope), mm."""
    import math
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    found = set()
    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(TopoDS.Edge(explorer.Current()))
        if curve.GetType() == GeomAbs_Line:
            found.add(round(GCPnts_AbscissaPoint.Length_s(curve), 4))
        explorer.Next()
    for i, (one, at_one) in enumerate(axes):
        for other, at_other in axes[i + 1:]:
            if abs(abs(sum(a * b for a, b in zip(one, other))) - 1) > 1e-6:
                continue
            gap = [at_other.X() - at_one.X(), at_other.Y() - at_one.Y(), at_other.Z() - at_one.Z()]
            along = sum(a * b for a, b in zip(gap, one))
            found.add(round(math.sqrt(max(0.0, sum(c * c for c in gap) - along * along)), 4))
    return found


def unshown_dimensions(spec: dict, shape) -> list[str]:
    """An issue for each length in the spec's "dimensions" that the solid does not show anywhere (see above). Angles, chamfers and
    threads are not lengths between faces and are left out."""
    rows = [row for row in spec.get('dimensions') or [] if isinstance(row.get('value'), (int, float)) and row['value'] > 0
            and not NOT_A_LENGTH.search(f"{row.get('name', '')} {row.get('unit', '')} {row.get('note', '')}")]
    if not rows:
        return []
    levels, rounds, slanted = part_sizes(shape)

    def gaps_across(ways):
        found = set()
        for way in ways:
            ordered = sorted({*levels[way], 0.0})   # the origin counts as a level: "hole x offset 130 mm" is measured from it (test_spec_guard)
            found.update(round(high - low, 4) for i, low in enumerate(ordered) for high in ordered[i + 1:])
        return found
    # where a round end bounds the part, its tip is no flat face: the overall box gives "overall length 99.06" (to the arc's tip, test_spec_guard 1.5)
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    low, high = box.CornerMin(), box.CornerMax()
    for way, (a, b) in zip(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), ((low.X(), high.X()), (low.Y(), high.Y()), (low.Z(), high.Z()))):
        levels.setdefault(way, set()).update({round(a, 4), round(b, 4)})
    every = set(rounds) | gaps_across(list(levels)) | slanted
    square = {axis: gaps_across([way for way in levels if abs(abs(way['xyz'.index(axis)]) - 1) < 1e-6]) for axis in 'xyz'}
    issues = []
    for row in rows:   # a size said to run along x, y or z must be a gap along that axis: a step height is not a width, nor a hole's size
        gaps = square[row['along']] if row.get('along') else every
        if not any(abs(gap - row['value']) <= DIMENSION_MATCH for gap in gaps):
            where = f", {row['view']} view" if row.get('view') else ''
            along = f' along {row["along"]}' if row.get('along') else ''
            issues.append(f'Dimension {row["id"]} ({row.get("name") or "unnamed"}, {row["value"]:g} mm{along}{where}) is not on the part: no two faces or '
                          f'hole centres are {row["value"]:g} mm apart{along}, and no hole or round is that size. Look at that view again: which two '
                          'edges does it measure between, and do the sizes next to it add up? Then fix the feature it belongs to, or the '
                          'dimension if it was misread.')
    return issues


# ---- the check -----------------------------------------------------------------------------------------------------------------

SCRATCH_FOLDER = ('User Library', '_SpecBuild')   # not hidden: files in a dot folder are skipped by the library and never built


def build_steps(spec: dict, root, name: str = 'SpecBuild') -> tuple[dict, list]:
    """Build a spec on the Studio's kernel with the part after every step as an output: (the evaluated workspace, the (feature, kind) of
    each step). The Studio builds only files in the library, so the MT goes into a scratch file there, named as its class, and is removed
    at once. A hidden folder was used before; once the library learned to skip dot folders (the .mt-held caches) nothing built there."""
    import uuid
    from mtstudio.harness import spec_mt
    from mtstudio.studio.studio_library import clear_scratch
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    root = Path(root).resolve()
    folder = root.joinpath(*SCRATCH_FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f'{name}_{uuid.uuid4().hex[:10]}'
    source, names = spec_mt.source(spec, stem, root=root, steps=True)
    target = folder / f'{stem}.mt'
    try:
        target.write_text(source, encoding='utf-8', newline='\n')
        result = evaluate_library_workspace(root, {'source_path': target.relative_to(root).as_posix(), 'source': source})
    finally:
        target.unlink(missing_ok=True)
        clear_scratch(folder)   # only when no other build is using it
    return result, names


KERNEL_HINTS = (
    (re.compile(r'rejected the sketch_extrude|command not done', re.I),
     'its outline does not make a clean closed face. Check that no point is listed twice, no edge has zero length and no edge crosses another'),
    (re.compile(r'constraints cannot all be met', re.I), 'its outline has a point listed twice or edges of zero length'),
    (re.compile(r'difference produced (\d+) separate solids', re.I), 'the cut splits the part into separate pieces; make it shallower or smaller so one piece is left'),
    (re.compile(r'meet only along an edge|apart and do not touch|do not all touch', re.I), 'the solids only touch along an edge or a point, or not at all; overlap them by a little'),
    (re.compile(r'left a loose chip', re.I), 'the solids overlap, but the kernel left a tiny loose piece where a tube end meets the other solid; change a size there slightly'),
    (re.compile(r'not on the edge of the sheet|at a corner where \d+ edges meet', re.I),
     'the point does not name one outer edge of the sheet: put it on the edge, away from its ends, on the face the flange should bend toward'),
)


def kernel_reason(warnings) -> str:
    """A kernel build warning as a reason the spec's writer can act on, with the kernel's own words after it."""
    text = '; '.join(str(row) for row in (warnings or [])[:2]) or 'no solid came out'
    text = re.sub(r'\s*Not built because .*$', '', text)
    for pattern, hint in KERNEL_HINTS:
        if pattern.search(text):
            return f'{hint}. (Kernel: {text[:300]})'
    return text[:400]


def _failed_step(spec: dict, root, names: list, warnings) -> tuple:
    """The spec feature whose MT failed: the kernel names a module ("Build error in cut11"), and spec_mt numbers its modules in building
    order, so the failed step is the first whose last module is at or after that number."""
    from mtstudio.harness import spec_mt
    found = re.search(r'error in ([A-Za-z_]+?)(\d+) \(', ' '.join(str(row) for row in warnings or []))
    if found:
        source, _ = spec_mt.source(spec, 'Steps', root=root, steps=True)
        ends = [int(number) for number in re.findall(r'output Solid step\d+ source (?:steps|algorithm)\.[A-Za-z_]+?(\d+)\b', source)]
        for index, end in enumerate(ends):
            if end >= int(found.group(2)) and index < len(names):
                return names[index]
    return names[0]


def build_studio(spec: dict, root=None) -> dict:
    """The spec built on the Studio's own kernel, as an MT model with the part after each step as an output: the way a spec with
    library operations is built, and the same measurements as `build`."""
    from mtstudio.harness import spec_mt
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.paths import REPO_ROOT
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    root = (Path(root) if root else REPO_ROOT / 'model_library').resolve()
    result, names = build_steps(spec, root)
    meshes, warnings = result.get('wireframe', {}).get('meshes', []), result.get('warnings', [])
    parts, _ = _shapes(meshes)
    if len(parts) != len(names):
        feature, kind = _failed_step(spec, root, names, warnings)
        raise SpecError(f'Feature {feature} ({kind}) does not build on the kernel: {kernel_reason(warnings)}')
    steps, before = [], 0.0
    for (feature, kind), (_, solid) in zip(names, parts):
        after = _measure(solid)
        mm = {**after, 'volume_mm3': after['volume_mm3'] * 1e9, 'size': [v * 1000 for v in after['size']], 'min': [v * 1000 for v in after['min']], 'max': [v * 1000 for v in after['max']]}
        steps.append({'feature': feature, 'kind': kind, 'volume_mm3': round(mm['volume_mm3'], 3), 'change_mm3': round(mm['volume_mm3'] - before, 3), 'bodies': mm['bodies']})
        before, span = mm['volume_mm3'], mm
    return {'volume_mm3': round(span['volume_mm3'], 3), 'size': [round(v, 4) for v in span['size']], 'min': [round(v, 4) for v in span['min']],
            'max': [round(v, 4) for v in span['max']], 'bodies': span['bodies'], 'steps': steps, 'resolved': {}, 'built_by': 'studio'}


def _as_mt_too(spec: dict, root, geometry: dict) -> tuple[dict | None, list[str]]:
    """The guard: a spec passes only when the MT that spec_mt writes for it builds on the Studio's kernel and makes the same part. The
    check builds a spec directly with Open CASCADE, which is quick and says where features sit; the part a person gets is the MT. Before
    this guard, 6 of 20 specs passed the check and their MT did not build (create bench, phase 0, 2026-11-26)."""
    try:
        studio = build_studio(spec, root)
    except SpecError as error:
        return None, [str(error)]
    except Exception as error:
        return None, [f'The spec does not build as MT ({type(error).__name__}: {str(error)[:200]}).']
    out = []
    if abs(studio['volume_mm3'] - geometry['volume_mm3']) > max(0.005 * abs(geometry['volume_mm3']), 1.0):
        out.append(f'Written as MT, the part is {studio["volume_mm3"]:g} mm3, not the {geometry["volume_mm3"]:g} mm3 the features make here. '
                   'An arc may turn the other way than meant: give each arc "ccw": true or false.')
    # the MT's own steps are what the person gets, so their body counts and volumes are the ones checked; the direct build adds where
    # each feature sits, which only it can say
    if [row['feature'] for row in studio['steps']] == [row['feature'] for row in geometry['steps']]:
        studio['steps'] = [{**mine, **({'where': theirs['where']} if theirs.get('where') else {})} for mine, theirs in zip(studio['steps'], geometry['steps'])]
    else:
        studio['steps'] = geometry['steps']
    return {**geometry, **{key: studio[key] for key in ('volume_mm3', 'size', 'min', 'max', 'bodies', 'steps')}, 'built_by': 'studio'}, out


def check(spec, root=None, pages: list | None = None) -> dict:
    """Everything the harness can say about a spec without a model: issues to fix, questions for a person, and the spec's own
    geometry. `ok` is true when there are no issues (questions may remain). With the drawing's `pages` (base64 pictures) the part is also
    laid over them (drawing_overlay): `fit` is what that found, and a part that does not fit the drawing's lines is an issue."""
    try:
        spec = clean(spec)
    except SpecError as error:
        return {'ok': False, 'issues': [str(error)], 'questions': [], 'geometry': None, 'spec': None, 'fit': None}
    issues, questions = [], list(spec['questions'])
    for feature in spec['features']:
        profile = feature.get('profile') or {}
        if 'outline' in profile:
            previous = profile['outline'][0]
            for number, row in enumerate(profile['outline'][1:], 2):
                if isinstance(row, dict):
                    start = previous['to'] if isinstance(previous, dict) else previous
                    near, far = math.dist(start, row['centre']), math.dist(row['to'], row['centre'])
                    if abs(near - far) > ARC_TOLERANCE:
                        issues.append(f'Feature {feature["id"]} point {number}: the arc\'s ends are {near:g} and {far:g} mm from its centre; both must be the radius.')
                    elif 'ccw' not in row and abs(abs(_sweep(start, row['to'], row['centre'])) - math.pi) < 1e-3:
                        issues.append(f'Feature {feature["id"]} point {number}: the arc is a half circle, so say which way it turns: "ccw": true or false.')
                previous = row
            points = _polyline(profile['outline'])
            crossing = _crossing(points) if all(not isinstance(row, dict) for row in profile['outline']) else None
            if crossing:
                issues.append(f'Feature {feature["id"]}: edges {crossing[0]} and {crossing[1]} of its outline cross. List the points in order round the outline.')
            elif _area(points) < 1e-6:
                issues.append(f'Feature {feature["id"]}: its outline has no area (the points lie on one line).')
    shape_issues = len(issues)   # the outlines' own problems: the geometry is built only without them
    by_id = {row['id']: row for row in spec['dimensions']}
    for chain in spec['chains']:
        missing = [name for name in [*chain['parts'], chain['total']] if name not in by_id]
        if missing:
            issues.append(f'A chain names dimensions that are not listed: {", ".join(missing)}.')
            continue
        total = sum(by_id[name]['value'] for name in chain['parts'])
        if abs(total - by_id[chain['total']]['value']) > 0.01:
            issues.append(f'Dimensions {" + ".join(chain["parts"])} add up to {total:g} mm, but {chain["total"]} says {by_id[chain["total"]]["value"]:g} mm. One of them is misread.')
    for row in spec['dimensions']:
        if row['confidence'] == 'unsure':
            questions.append(f'Is {row["name"] or row["id"]} {row["value"]:g} {row["unit"]}' + (f' ({row["view"]})' if row['view'] else '') + '?' + (f' {row["note"]}' if row['note'] else ''))
    geometry, shape, fit = None, None, None
    if not shape_issues:
        try:
            geometry = build_studio(spec, root) if any(row['kind'] == 'op' for row in spec['features']) else build(spec, keep=True)
            shape = geometry.pop('shape', None)   # measured here, never stored
            if shape is not None:
                issues.extend(unshown_dimensions(spec, shape))
                fit = _laid_over(shape, spec, pages)
        except SpecError as error:
            issues.append(str(error))
        except Exception as error:   # the kernel refused a profile: say which way it failed, the model can rewrite it
            issues.append(f'The features could not be built into a solid ({why(error)}). Check each outline closes and each depth is right.')
        if geometry and root is not None and geometry.get('built_by') != 'studio' and (Path(root) / 'Standard Library').is_dir():   # a library that can build MT
            studio, problems = _as_mt_too(spec, root, geometry)
            issues.extend(problems)
            geometry = studio or geometry
    if fit and fit['issue']:
        issues.append(fit['issue'])
    if geometry:
        previous_bodies = [1] + [row['bodies'] for row in geometry['steps'][:-1]]
        for step, bodies_before in zip(geometry['steps'], previous_bodies):
            if step['kind'] == 'op' and abs(step['change_mm3']) < 1e-6 and step is not geometry['steps'][0]:
                issues.append(f'Feature {step["feature"]} changes nothing: check its inputs (a position off the part, a size of zero).')
            if step['kind'] in ('cut', 'hole') and abs(step['change_mm3']) < 1e-6:
                issues.append(f'Feature {step["feature"]} cuts nothing: its profile, position or depth misses the part.' + step.get('where', ''))
            elif step['kind'] in ('cut', 'hole') and step['bodies'] > max(1, bodies_before):
                issues.append(f'Feature {step["feature"]} cuts the part into {step["bodies"]} pieces: it is too wide for the material round it, or the part '
                              'is too thin where it cuts. Make the cut smaller, move it, or make the part wider there.')
            if step['kind'] in ('fillet', 'chamfer') and abs(step['change_mm3']) < 1e-6:
                issues.append(f'Feature {step["feature"]} changes nothing: check its edge points.')
            if step['kind'] in ('pattern', 'mirror') and step['bodies'] > 1:
                issues.append(f'Feature {step["feature"]} puts copies off the part: the result is {step["bodies"]} separate solids.')
            if step['kind'] == 'add' and step['bodies'] > 1:
                issues.append(f'Feature {step["feature"]} does not touch the part: the result is {step["bodies"]} separate solids.' + step.get('where', '') +
                              ' A feature on a face is easiest as a sketch on {"face_at": [a point on that face]}.')
            if step['kind'] == 'add' and step['change_mm3'] <= 1e-6 and step is not geometry['steps'][0]:
                issues.append(f'Feature {step["feature"]} adds nothing: it lies inside the part already.' + step.get('where', ''))
        if spec['overall']:
            for axis, measured in zip('xyz', geometry['size']):
                stated = spec['overall'][axis]
                if abs(measured - stated) > SIZE_TOLERANCE:
                    issues.append(f'The features are {measured:g} mm along {axis}, but the overall size says {stated:g} mm. A feature is the wrong size or in the wrong place, or the overall size is misread.')
        for view in spec['views']:
            if not whole_view(view):   # a close-up or a section shows part of the part, often scaled
                continue
            (ia, ib), _ = PLANES[view['axes']]
            for label, stated_size, measured in (('width', view['width'], geometry['size'][ia]), ('height', view['height'], geometry['size'][ib])):
                if abs(measured - stated_size) > SIZE_TOLERANCE:
                    issues.append(f'The {view["name"]} view is {stated_size:g} mm in {label}, but the features are {measured:g} mm along {"xyz"[ia if label == "width" else ib]}. '
                                  'Read that view again: one feature has the wrong size, or is on the wrong plane.')
        if spec['stated'].get('volume_mm3'):
            stated_volume = spec['stated']['volume_mm3']
            if abs(geometry['volume_mm3'] - stated_volume) > max(VOLUME_TOLERANCE * stated_volume, 1.0):
                issues.append(f'The drawing states a volume of {stated_volume:g} mm3, but the features make {geometry["volume_mm3"]:g} mm3 '
                              f'({100 * (geometry["volume_mm3"] - stated_volume) / stated_volume:+.1f} %). Some size or feature is misread.')
        if not spec['overall'] and not spec['views']:
            questions.append('The spec gives no overall size, so nothing checks that the features add up to the part on the drawing. What are the overall length, width and height?')
    return {'ok': not issues, 'issues': issues, 'questions': questions, 'geometry': geometry, 'spec': spec, 'fit': fit}


_LAID: dict = {}   # the last comparisons: a reading is checked by the reader and again when it is saved, and each takes seconds


def _laid_over(shape, spec: dict, pages: list | None) -> dict | None:
    """The part laid over the drawing (drawing_overlay.compare); None when there is no drawing, it is not to scale (its written sizes are
    then all there is to go by), or nothing can be said."""
    if not pages or spec.get('not_to_scale'):
        return None
    from mtstudio.harness import drawing_overlay
    views = [view for view in spec['views'] if whole_view(view)]
    key = hashlib.sha1(json.dumps([spec['features'], views, pages], sort_keys=True).encode()).hexdigest()
    if key not in _LAID:
        try:
            found = drawing_overlay.compare(shape, views, pages)
        except Exception:   # noqa: BLE001  (a page or a part it cannot lay out is no finding)
            found = None
        while len(_LAID) >= 32:
            _LAID.pop(next(iter(_LAID)), None)
        _LAID[key] = found
    return _LAID[key]


# ---- what the finished model must match ----------------------------------------------------------------------------------------

def requirements(geometry: dict, *, tolerance: float = VOLUME_TOLERANCE) -> list[dict]:
    """Brief requirements that hold the model to the spec: one solid, its size along each axis, and its volume."""
    source = {'kind': 'agent', 'ref': '/'.join(SPEC_PATH), 'note': 'from the part spec'}
    rows = [{'id': 'SPEC_SOLID', 'title': 'One solid, as the spec', 'quantity': 'solids', 'op': '==', 'limit': 1, 'tolerance': 0, 'unit': 'count',
             'priority': 'must', 'source': source, 'check': {'evaluator': 'model.builds', 'quantity': 'solids'}}]
    for axis, size in zip('XYZ', geometry['size']):
        rows.append({'id': f'SPEC_SIZE_{axis}', 'title': f'Size along {axis.lower()} as the spec', 'quantity': f'size_{axis.lower()}', 'op': '==', 'limit': size / 1000,
                     'tolerance': 0.0001, 'unit': 'm', 'priority': 'must', 'source': source, 'check': {'evaluator': 'geometry.mass', 'quantity': f'size_{axis.lower()}'}})
    volume = geometry['volume_mm3'] * 1e-9
    rows.append({'id': 'SPEC_VOLUME', 'title': 'Volume as the spec', 'quantity': 'volume', 'op': 'between', 'limit': volume * (1 - tolerance), 'limit_high': volume * (1 + tolerance),
                 'unit': 'm3', 'priority': 'must', 'source': source, 'check': {'evaluator': 'geometry.mass', 'quantity': 'volume'}})
    return rows


def describe(feature: dict) -> str:
    """One feature in a line of words, for an agent or a table."""
    kind = feature['kind']
    if kind in ('add', 'cut'):
        profile = feature['profile']
        shape = (f'circle centre {profile["circle"]["centre"]} diameter {profile["circle"]["diameter"]:g}' if 'circle' in profile
                 else 'outline ' + json.dumps(profile['outline'], separators=(',', ':')))
        plane = (feature['plane'] if isinstance(feature['plane'], str) else f'the face at {feature["plane"]["face_at"]}' if 'face_at' in feature['plane']
                 else 'plane ' + json.dumps(feature['plane'], separators=(',', ':')))
        if feature.get('revolve'):
            how = f'revolved {feature["revolve"]["angle"]:g} degrees about {feature["revolve"]["axis"]}'
        else:
            how = 'through all' if feature.get('through') else f'from {feature["depth"][0]:g} to {feature["depth"][1]:g} along the plane normal'
        return f'{kind} on {plane}, {shape}, {how}'
    if kind == 'hole':
        extra = ''.join([f', counterbore diameter {feature["counterbore"]["diameter"]:g} depth {feature["counterbore"]["depth"]:g}' if feature.get('counterbore') else '',
                         f', countersink diameter {feature["countersink"]["diameter"]:g} at {feature["countersink"]["angle"]:g} degrees' if feature.get('countersink') else ''])
        return f'hole diameter {feature["diameter"]:g} at {feature["at"]} along {feature["direction"]}, ' + ('through' if feature.get('through') else f'depth {feature["depth"]:g}') + extra
    if kind in ('fillet', 'chamfer'):
        return f'{kind} {feature["size"]:g} on the edges at {feature["edges"]}'
    if kind == 'pattern':
        if 'linear' in feature:
            line = feature['linear']
            return f'{line["count"]} in a row of {", ".join(feature["of"])}, {line["spacing"]:g} apart along {line["direction"]}'
        ring = feature['circular']
        return f'{ring["count"]} round an axis of {", ".join(feature["of"])}: centre {ring["centre"]}, axis {ring["axis"]}, over {ring["angle"]:g} degrees'
    if kind == 'op':
        return f'{feature["class"]} ({feature.get("result") or "as the class does"}) with ' + json.dumps(feature['inputs'], separators=(', ', ': '))[:400]
    return f'mirror of {", ".join(feature["of"])} in the plane through {feature["point"]} with normal {feature["normal"]}'


def as_text(spec: dict, geometry: dict | None = None) -> str:
    """The spec for an agent's opening message: short, one feature a line, then what the result must measure."""
    lines = [f'Part spec{": " + spec["title"] if spec.get("title") else ""} (millimetres).']
    if spec.get('origin'):
        lines.append('Origin: ' + spec['origin'])
    for feature in spec['features']:
        lines.append(f'- {feature["id"]}: {describe(feature)}.' + (f' {feature["note"]}' if feature.get('note') else ''))
    for note in spec.get('notes') or []:
        lines.append('- Note: ' + note)
    if geometry:
        lines.append(f'Built from the spec: size {" x ".join(f"{v:g}" for v in geometry["size"])} mm, volume {geometry["volume_mm3"]:g} mm3, {geometry["bodies"]} solid.')
        lines.append('Volume after each feature: ' + ', '.join(f'{row["feature"]} {row["volume_mm3"]:g}' for row in geometry['steps']) + ' mm3.')
    return '\n'.join(lines)


# ---- the file ------------------------------------------------------------------------------------------------------------------

def path_for(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*SPEC_PATH)


def read(root, project) -> dict | None:
    target = path_for(root, project)
    if not target.is_file():
        return None
    return json.loads(target.read_text(encoding='utf-8'))


def source_pages(root, project, spec: dict) -> list:
    """The drawing's pages the spec was read from (base64); empty when there are none or they are gone."""
    from mtstudio.harness import runs
    try:
        return runs.attachment_images(root, {'project': project, 'attachments': list(spec.get('sources') or [])})
    except Exception:   # noqa: BLE001
        return []


def write(root, project, spec) -> dict:
    """Check the spec and save it with what the check found; a spec that cannot be read is refused, one with issues is kept so a
    person can fix it."""
    result = check(spec, pages=source_pages(root, project, spec))
    if result['spec'] is None:
        raise SpecError(result['issues'][0])
    stored = {**result['spec'], 'check': {key: result[key] for key in ('ok', 'issues', 'questions', 'geometry')}}
    if result['fit']:   # how well it lies on the drawing, for the cards and the finished part's check
        stored['check']['drawing_fit'] = {key: result['fit'][key] for key in ('fits', 'score', 'views')}
    target = path_for(root, project)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=target.parent, suffix='.tmp')
    with os.fdopen(handle, 'w', encoding='utf-8') as out:
        json.dump(stored, out, indent=2)
    os.replace(temporary, target)
    return stored


# ---- versions: the spec is a reading of the drawing, and a later look may correct it -------------------------------------------------
# (the user, 2026-12-11: "the part spec is not a one-time ground truth"). Every change a re-read makes is kept as a numbered version
# with a note of what changed and why, beside the live spec.json, so a person can see how the reading moved and go back.

VERSIONS_FOLDER = ('harness', 'spec_versions')


def _versions_folder(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*VERSIONS_FOLDER)


def versions(root, project) -> list[dict]:
    """The spec's change log, oldest first: [{version, at, by, note, changes}]."""
    target = _versions_folder(root, project) / 'log.json'
    return json.loads(target.read_text(encoding='utf-8')) if target.is_file() else []


def _number_text(value) -> str:
    return f'{value:g}' if isinstance(value, (int, float)) and not isinstance(value, bool) else json.dumps(value)


def changes(old: dict | None, new: dict | None) -> list[str]:
    """What differs between two readings of a drawing, in words: dimensions by id, features by id, the overall size, and the questions and
    assumptions dropped or added. The check's own results are not compared."""
    old, new, out = old or {}, new or {}, []
    for key in ('x', 'y', 'z'):
        was, now_ = (old.get('overall') or {}).get(key), (new.get('overall') or {}).get(key)
        if was != now_:
            out.append(f'overall {key}: {_number_text(was)} -> {_number_text(now_)}')

    def by_id(rows):
        return {str(row.get('id')): row for row in rows or [] if isinstance(row, dict)}
    was_dims, now_dims = by_id(old.get('dimensions')), by_id(new.get('dimensions'))
    for key in now_dims:
        before, after = was_dims.get(key), now_dims[key]
        label = f'{key} ({after.get("name") or "unnamed"})'
        if before is None:
            out.append(f'dimension {label} added: {_number_text(after.get("value"))}')
            continue
        for field in ('value', 'along', 'view', 'confidence'):
            if before.get(field) != after.get(field):
                out.append(f'dimension {label} {field}: {_number_text(before.get(field))} -> {_number_text(after.get(field))}')
    out += [f'dimension {key} ({row.get("name") or "unnamed"}) removed' for key, row in was_dims.items() if key not in now_dims]
    was_features, now_features = by_id(old.get('features')), by_id(new.get('features'))
    for key, after in now_features.items():
        before = was_features.get(key)
        if before is None:
            out.append(f'feature {key} added ({after.get("kind")})')
            continue
        moved = [field for field in sorted(set(before) | set(after)) if json.dumps(before.get(field), sort_keys=True) != json.dumps(after.get(field), sort_keys=True)]
        for field in moved[:4]:
            out.append(f'feature {key} {field}: {json.dumps(before.get(field))[:120]} -> {json.dumps(after.get(field))[:120]}')
    out += [f'feature {key} removed' for key in was_features if key not in now_features]
    for field in ('questions', 'assumptions'):
        was_rows, now_rows = [str(row) for row in old.get(field) or []], [str(row) for row in new.get(field) or []]
        out += [f'{field[:-1]} settled: {row[:160]}' for row in was_rows if row not in now_rows]
        out += [f'{field[:-1]} added: {row[:160]}' for row in now_rows if row not in was_rows]
    return out


def save_version(root, project, spec: dict, *, note: str, by: str = '') -> dict:
    """Save a corrected spec as the next version: the spec as it was is kept first (as version 1 when no version was kept yet), the new
    one is checked and written as the live spec, and the log says what changed and why. -> {stored, version, changes}."""
    folder = _versions_folder(root, project)
    folder.mkdir(parents=True, exist_ok=True)
    log = versions(root, project)
    previous = read(root, project)
    if not log and previous is not None:   # the reading every later version is compared with
        (folder / 'v1.json').write_text(json.dumps(previous, indent=2), encoding='utf-8')
        log.append({'version': 1, 'at': now(), 'by': 'the drawing reader', 'note': 'as first read', 'changes': []})
    found = changes(previous, spec)
    stored = write(root, project, spec)
    if previous and previous.get('accepted'):   # a person accepted the old reading: the new one is theirs to accept again (the brief keeps
        stored.pop('accepted', None)            # the old spec's agreed sizes until they do; an agent cannot change an agreed requirement)
        target = path_for(root, project)
        target.write_text(json.dumps(stored, indent=2), encoding='utf-8')
        found.append('the spec was accepted before this change: a person must accept it again')
    number = (log[-1]['version'] + 1) if log else 1
    (folder / f'v{number}.json').write_text(json.dumps(stored, indent=2), encoding='utf-8')
    log.append({'version': number, 'at': now(), 'by': str(by or '')[:120], 'note': str(note or '')[:600], 'changes': found[:40]})
    (folder / 'log.json').write_text(json.dumps(log, indent=2), encoding='utf-8')
    return {'stored': stored, 'version': number, 'changes': found}


# ---- the agent's tool ----------------------------------------------------------------------------------------------------------

def _tool_read(context):
    from mtstudio.harness.tools import ToolError, result, source
    project = context.state.get('project') or getattr(context, 'project', None)
    stored = read(context.root, project) if project else None
    if not stored:
        raise ToolError('This project has no part spec.', hint='Work from the task and the attached drawing instead.')
    found = stored.get('check') or {}
    return result({'spec': {key: stored.get(key) for key in ('title', 'origin', 'overall', 'features', 'dimensions', 'notes', 'assumptions')},
                   'geometry': found.get('geometry'), 'issues': found.get('issues', []), 'questions': found.get('questions', []),
                   'version': (versions(context.root, project) or [{'version': 1}])[-1]['version'],
                   'text': as_text(stored, found.get('geometry'))}, [source('model', '/'.join(SPEC_PATH))])


def register_tools():
    from mtstudio.harness.tools import Tool, register
    register(Tool('spec.read', 'Read the part spec', 'The part spec a person checked: every feature in building order (profile, plane, depth), the dimensions read from '
                  'the drawing, and what the finished part must measure (size, volume after each feature, one solid). Build the features in that order and compare '
                  'the volume after each one with draft_measure geometry.mass.', (), _tool_read,
                  returns='{spec, geometry: {size, volume_mm3, steps: [{feature, volume_mm3}]}, issues, questions, text}'))


register_tools()
