"""A checked part spec written out as an MT model, in the Studio's own operations.

This is the plain, mechanical build of a spec (no agent): what a drawing reader's spec makes, saved so a person can open it, measure
it and compare it with a hand build. An agent's build from the same spec is a separate run.

Each sketched feature is drawn on the XY plane in its own frame (a, b along x, y; extruded up z) and then turned and moved onto its
plane, so a sloped face is no different from a flat one. Holes are cylinders and cones along their direction; fillets and chamfers
pick the edges nearest the spec's points; patterns and mirrors copy earlier features' solids and add or cut them as the originals were.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.harness import part_spec
from mtstudio.language.mt_words import inputs_now


def _mm(value: float) -> str:
    return f'{value:.6g} mm'


def _m(value: float) -> str:
    return f'{value / 1000:.9g}'


def _rotation(u, v, n) -> tuple[list, float]:
    """The axis and angle (degrees) of the rotation taking x, y, z onto u, v, n (a right-handed frame)."""
    r = [[u[0], v[0], n[0]], [u[1], v[1], n[1]], [u[2], v[2], n[2]]]
    trace = r[0][0] + r[1][1] + r[2][2]
    angle = math.acos(max(-1.0, min(1.0, (trace - 1) / 2)))
    if angle < 1e-9:
        return [0.0, 0.0, 1.0], 0.0
    if abs(angle - math.pi) < 1e-6:   # a half turn: the axis from the diagonal
        axis = [math.sqrt(max(0.0, (r[i][i] + 1) / 2)) for i in range(3)]
        index = max(range(3), key=lambda i: axis[i])
        for j in range(3):
            if j != index:
                axis[j] = r[index][j] / (2 * axis[index])
        return axis, 180.0
    s = 2 * math.sin(angle)
    return [(r[2][1] - r[1][2]) / s, (r[0][2] - r[2][0]) / s, (r[1][0] - r[0][1]) / s], math.degrees(angle)


class Writer:
    def __init__(self, geometry: dict | None, overall: dict | None = None, library=None):
        self.lines, self.counter, self.library = [], 0, library
        if geometry:
            low, high = geometry['min'], geometry['max']
        else:   # not built yet: the stated size, or a generous box round the origin
            size = [overall[axis] for axis in 'xyz'] if overall else [500.0] * 3
            low, high = [-s for s in size], [2 * s for s in size]
        self.box = (low, high)
        self.margin = 1.0 + 0.2 * math.dist(low, high)

    def name(self, stem: str) -> str:
        self.counter += 1
        return f'{stem}{self.counter}'

    def add(self, *rows: str):
        self.lines.extend(rows)

    def point(self, xyz) -> str:
        name = self.name('pt')
        self.add(f'module Geometry.Points.PointXYZ {name}; {name}.x = {_mm(xyz[0])}; {name}.y = {_mm(xyz[1])}; {name}.z = {_mm(xyz[2])};')
        return f'{name}.point'

    def line(self, start, end) -> str:
        name = self.name('ax')
        self.add(f'module Geometry.Curves.TwoPointLine {name}; {name}.startPoint = {self.point(start)}; {name}.endPoint = {self.point(end)};')
        return f'{name}.line'

    def rotate(self, solid: str, axis, angle: float, centre=(0.0, 0.0, 0.0)) -> str:
        if abs(angle) < 1e-9:
            return solid
        name = self.name('turn')
        line = self.line(centre, [centre[i] + axis[i] for i in range(3)])
        self.add(f'module Geometry.Operations.RotateSolid {name}; {name}.solid = {solid}; {name}.axis = {line}; {name}.angle = {angle:.9g} deg;')
        return f'{name}.solid'

    def move(self, solid: str, offset) -> str:
        if max(abs(c) for c in offset) < 1e-9:
            return solid
        name = self.name('move')
        self.add(f'module Geometry.Operations.TranslateSolid {name}; {name}.solid = {solid}; {name}.dx = {_mm(offset[0])}; {name}.dy = {_mm(offset[1])}; {name}.dz = {_mm(offset[2])};')
        return f'{name}.solid'

    def reach(self, origin, direction) -> tuple[float, float]:
        low, high = self.box
        corners = [[(low, high)[k >> i & 1][i] for i in range(3)] for k in range(8)]
        along = [sum((corner[i] - origin[i]) * direction[i] for i in range(3)) for corner in corners]
        return min(along) - self.margin, max(along) + self.margin

    def sketch(self, feature: dict, flip: bool) -> str:
        """The feature's profile on the XY plane, b turned over when the frame is left-handed."""
        name = self.name('sketch')
        self.add(f'module Geometry.Planes.StandardPlane {name}_xy; {name}_xy.orientation = "XY";', f'module Geometry.Sketches.Sketch {name};', f'{name}.plane = {name}_xy.plane;')
        entities = _entities(feature['profile'], -1.0 if flip else 1.0)
        self.add(f'{name}.entities = [' + ', '.join(f'"{row}"' for row in entities) + '];')
        return name

    def plane(self, plane, current: str | None) -> str:
        """A plane module for a spec plane, with the Studio's own sketch axes: XY, XZ, YZ, a face of the part, or a point and normal."""
        name = self.name('plane')
        if isinstance(plane, str):
            self.add(f'module Geometry.Planes.StandardPlane {name}; {name}.orientation = "{plane}";')
        elif 'face_at' in plane:
            if current is None:
                raise part_spec.SpecError('A plane on a face needs a part to have the face.')
            self.add(f'module Geometry.Planes.PlaneFromFace {name}; {name}.solid = {current}; {name}.at = [{self.point(plane["face_at"])}]; {name}.origin = "picked point";')
        else:
            n = plane['normal']
            self.add(f'module Geometry.Planes.PlaneThroughPointNormal {name}; {name}.point = {self.point(plane["origin"])}; {name}.nx = {n[0]:.12g}; {name}.ny = {n[1]:.12g}; {name}.nz = {n[2]:.12g};')
        return f'{name}.plane'

    def sketch_on(self, plane_ref: str, profile: dict) -> str:
        name = self.name('sketch')
        self.add(f'module Geometry.Sketches.Sketch {name};', f'{name}.plane = {plane_ref};',
                 f'{name}.entities = [' + ', '.join(f'"{row}"' for row in _entities(profile, 1.0)) + '];')
        return name

    def on_face(self, feature: dict, current: str) -> str:
        """An add or cut sketched on a face of the part: PlaneFromFace, offset to where the depth starts, extruded along the face's outward normal."""
        if feature.get('revolve'):
            raise part_spec.SpecError(f'Feature {feature["id"]}: a revolve needs a plane with numbers ({{"origin", "normal", "u"}}), not a face.')
        base = self.plane(feature['plane'], current)
        if feature.get('through'):
            span = math.dist(*self.box) + self.margin
            low, high = -span, span
        else:
            low, high = feature['depth']
        if abs(low) > 1e-9:
            name = self.name('offset')
            self.add(f'module Geometry.Planes.OffsetPlane {name}; {name}.plane = {base}; {name}.distance = {_mm(low)};')
            base = f'{name}.plane'
        sketch = self.sketch_on(base, feature['profile'])
        name = self.name('extrude')
        self.add(f'module Geometry.Solids.ExtrudeClosedProfile {name}; {name}.profile = {sketch}.profile; {name}.plane = {sketch}.plane; {name}.distance = {_mm(high - low)};')
        return f'{name}.solid'

    def value(self, klass, port: dict, value, current: str | None, tools: dict, where: str) -> str:
        """A spec value as MT for one input of a library class, by the input's type."""
        kind = port['type']
        if kind.startswith('List<') and kind.endswith('>'):
            if not isinstance(value, list):
                raise part_spec.SpecError(f'{where}: {port["name"]} is a list ({kind}).')
            inner = {**port, 'type': kind[5:-1]}
            return '[' + ', '.join(self.value(klass, inner, item, current, tools, where) for item in value) + ']'
        try:
            if kind == 'Length':
                return _mm(float(value))
            if kind == 'Angle':
                return f'{float(value):.9g} deg'
            if kind in ('Real', 'Integer', 'Number'):
                return f'{int(value)}' if kind == 'Integer' else f'{float(value):.12g}'
        except (TypeError, ValueError):
            raise part_spec.SpecError(f'{where}: {port["name"]} is a number ({kind}{", millimetres" if kind == "Length" else ", degrees" if kind == "Angle" else ""}), not {value!r}.') from None
        if kind == 'Boolean':
            return 'true' if bool(value) else 'false'
        if kind == 'String':
            return '"' + str(value).replace('"', "'") + '"'
        if kind == 'Point':
            return self.point(part_spec._triple(value, f'{where} {port["name"]}'))
        if kind == 'Line':
            if not isinstance(value, list) or len(value) != 2:
                raise part_spec.SpecError(f'{where}: {port["name"]} is a line [[x, y, z], [x, y, z]].')
            return self.line(part_spec._triple(value[0], where), part_spec._triple(value[1], where))
        if kind == 'Plane':
            return self.plane(part_spec._plane(value, where), current)
        if kind == 'Curve':   # a polyline through the points
            if not isinstance(value, list) or len(value) < 2:
                raise part_spec.SpecError(f'{where}: {port["name"]} is a curve: a list of two or more points [[x, y, z], ...], joined by straight lines.')
            name = self.name('path')
            self.add(f'module Geometry.Curves.Polyline {name}; {name}.points = [' + ', '.join(self.point(part_spec._triple(row, where)) for row in value) + '];')
            return f'{name}.curve'
        if kind in ('ClosedProfile', 'Profile'):
            if not isinstance(value, dict) or 'plane' not in value:
                raise part_spec.SpecError(f'{where}: {port["name"]} is a profile {{"plane": P, "outline": [...]}} or {{"plane": P, "circle": {{...}}}}.')
            return self.sketch_on(self.plane(part_spec._plane(value['plane'], where), current), part_spec._profile(value, where)) + '.profile'
        if kind == 'Solid':
            if value in tools:
                return tools[value][0][0]
            raise part_spec.SpecError(f'{where}: {port["name"]} is a solid: the id of an earlier add, cut or op feature.')
        raise part_spec.SpecError(f'{where}: {klass.name}.{port["name"]} is a {kind}, which a spec cannot give yet. Use another class, or write it in notes.')

    def op(self, feature: dict, current: str | None, tools: dict) -> tuple[str, str]:
        """A library class with the spec's inputs: (its solid, what to do with it: replace, add or cut)."""
        where = f'Feature {feature["id"]}'
        klass, candidates = self.library.resolve(feature['class'], 'standard')
        if klass is None:
            close = [item.qualified_name for item in candidates] or self.library.suggest(feature['class'])
            raise part_spec.SpecError(f'{where}: the library has no class {feature["class"]!r}' + (f'; did you mean {", ".join(close[:4])}?' if close else '.'))
        outputs = [row for row in klass.outputs if row['type'] == 'Solid']
        if not outputs:
            raise part_spec.SpecError(f'{where}: {klass.qualified_name} does not make a solid.')
        ports = {row['name']: row for row in klass.inputs}
        feature['inputs'] = inputs_now(klass.qualified_name, feature['inputs'])
        unknown = [name for name in feature['inputs'] if name not in ports]
        if unknown:
            raise part_spec.SpecError(f'{where}: {klass.name} has no input {", ".join(unknown)}; its inputs are ' +
                                      ', '.join(f'{row["name"]} ({row["type"]})' for row in klass.inputs) + '.')
        given = dict(feature['inputs'])
        wired = next((row['name'] for row in klass.inputs if row['type'] == 'Solid' and row['name'] not in given), None) if current else None
        result = feature['result'] or ('replace' if wired else 'add')
        if result == 'replace' and not wired:
            raise part_spec.SpecError(f'{where}: {klass.name} has no solid input to take the part, so it cannot change it; say "result": "add" or "cut".')
        missing = [row['name'] for row in klass.inputs if row['required'] and row['name'] not in given and row['name'] != (wired if result == 'replace' else None)]
        if missing:
            raise part_spec.SpecError(f'{where}: {klass.name} needs {", ".join(missing)}.')
        node = self.name('op')
        settings = []
        if result == 'replace':
            settings.append(f'{node}.{wired} = {current};')
        for key, value in given.items():
            settings.append(f'{node}.{key} = {self.value(klass, ports[key], value, current, tools, where)};')
        self.add(f'module {klass.qualified_name} {node};', *settings)
        return f'{node}.{outputs[0]["name"]}', result

    def placed(self, feature: dict) -> str:
        """An add or cut feature's solid, in place."""
        origin, u, v, n = part_spec.frame(feature['plane'])
        flip = sum(u[i] * part_spec._cross(v, n)[i] for i in range(3)) < 0   # u . (v x n) < 0: a left-handed frame (XZ is one)
        v_right = [-c for c in v] if flip else list(v)
        sketch = self.sketch(feature, flip)
        if feature.get('revolve'):
            (a0, b0), (a1, b1) = feature['revolve']['axis']
            sign = -1.0 if flip else 1.0
            name = self.name('revolve')
            self.add(f'module Geometry.Solids.RevolveProfile {name}; {name}.profile = {sketch}.profile; {name}.axis = {self.line([a0, sign * b0, 0], [a1, sign * b1, 0])}; '
                     f'{name}.angle = {feature["revolve"]["angle"]:.9g} deg;')
            solid, base = f'{name}.solid', list(origin)
        else:
            low, high = self.reach(origin, n) if feature.get('through') else feature['depth']
            name = self.name('extrude')
            self.add(f'module Geometry.Solids.ExtrudeClosedProfile {name}; {name}.profile = {sketch}.profile; {name}.plane = {sketch}.plane; {name}.distance = {_mm(high - low)};')
            solid, base = f'{name}.solid', [origin[i] + low * n[i] for i in range(3)]
        axis, angle = _rotation(u, v_right, n)
        return self.move(self.rotate(solid, axis, angle), base)

    def hole(self, feature: dict) -> list[str]:
        tools = []
        at, direction = feature['at'], feature['direction']
        length = self.reach(at, direction)[1] if feature.get('through') else feature['depth']
        parts = [('cylinder', length, feature['diameter'] / 2, feature['diameter'] / 2)]
        if feature.get('counterbore'):
            parts.append(('cylinder', feature['counterbore']['depth'], feature['counterbore']['diameter'] / 2, feature['counterbore']['diameter'] / 2))
        if feature.get('countersink'):
            outer = feature['countersink']['diameter'] / 2
            parts.append(('cone', (outer - feature['diameter'] / 2) / math.tan(math.radians(feature['countersink']['angle'] / 2)), outer, feature['diameter'] / 2))
        back = 0.01
        for kind, deep, r0, r1 in parts:
            start = [at[i] - back * direction[i] for i in range(3)] if kind == 'cylinder' else list(at)
            end = [start[i] + (deep + (back if kind == 'cylinder' else 0)) * direction[i] for i in range(3)]
            name = self.name('drill' if kind == 'cylinder' else 'sink')
            if kind == 'cylinder':
                self.add(f'module Geometry.Solids.Cylinder {name}; {name}.axis = {self.line(start, end)}; {name}.radius = {_mm(r0)};')
            else:
                self.add(f'module Geometry.Solids.Cone {name}; {name}.axis = {self.line(start, end)}; {name}.radiusStart = {_mm(r0)}; {name}.radiusEnd = {_mm(r1)};')
            tools.append(f'{name}.solid')
        return tools

    def combine(self, current: str | None, solid: str, kind: str) -> str:
        if current is None:
            return solid
        name = self.name('union' if kind == 'add' else 'cut')
        module = 'BooleanUnion' if kind == 'add' else 'BooleanDifference'
        self.add(f'module Geometry.Boolean.{module} {name}; {name}.target = {current}; {name}.tool = {solid};')
        return f'{name}.solid'

    def copy(self, feature: dict, solid: str) -> list[str]:
        if feature['kind'] == 'mirror':
            name = self.name('mirror')
            n = feature['normal']
            self.add(f'module Geometry.Operations.MirrorSolid {name}; {name}.solid = {solid}; {name}.point = {self.point(feature["point"])}; '
                     f'{name}.nx = {n[0]:.9g}; {name}.ny = {n[1]:.9g}; {name}.nz = {n[2]:.9g}; {name}.keepOriginal = false;')
            return [f'{name}.solid']
        if 'linear' in feature:
            line = feature['linear']
            return [self.move(solid, [c * line['spacing'] * index for c in line['direction']]) for index in range(1, line['count'])]
        ring = feature['circular']
        step = ring['angle'] / ring['count'] if ring['angle'] >= 360 - 1e-9 else ring['angle'] / (ring['count'] - 1)
        return [self.rotate(solid, ring['axis'], step * index, ring['centre']) for index in range(1, ring['count'])]


def _entities(profile: dict, sign: float) -> list[str]:
    if 'circle' in profile:
        centre = profile['circle']['centre']
        return [f'point c {_m(centre[0])} {_m(sign * centre[1])} fixed', f'circle c1 c {_m(profile["circle"]["diameter"] / 2)}']
    entities, corners, number = [], [], 0

    def point(a, b):
        nonlocal number
        number += 1
        entities.append(f'point p{number} {_m(a)} {_m(sign * b)} fixed')
        return f'p{number}'
    for row in profile['outline']:
        corners.append((point(*row['to']), row) if isinstance(row, dict) else (point(*row), None))
    edges = []
    for index in range(len(corners)):
        start, (end, arc) = corners[index - 1][0], corners[index]   # the edge into each corner; the first comes round from the last
        if not arc:
            edges.append(f'line l{index} {start} {end}')
            continue
        centre = point(*arc['centre'])
        ccw = arc.get('ccw')
        if ccw is None:
            ccw = part_spec._sweep(_xy(corners, index - 1, profile), arc['to'], arc['centre']) > 0
        ccw = ccw if sign > 0 else not ccw   # turning b over turns the arc's direction round
        edges.append(f'arc a{index} {centre} {start} {end}' if ccw else f'arc a{index} {centre} {end} {start}')
    return entities + edges


def _xy(corners, index, profile):
    row = profile['outline'][index]
    return row['to'] if isinstance(row, dict) else row


def to_mt(spec: dict, name: str, note: str = '', root=None) -> str:
    """The spec as MT source. Raises SpecError on a spec that does not build."""
    spec = part_spec.clean(spec)
    found = part_spec.check(spec, root)
    if not found.get('geometry'):
        raise part_spec.SpecError('The spec does not build: ' + '; '.join(found['issues'][:3]))
    return source(spec, name, note, geometry=found['geometry'], root=root)[0]


def source(spec: dict, name: str, note: str = '', *, geometry: dict | None = None, root=None, steps: bool = False) -> tuple[str, list]:
    """The MT text of a cleaned spec, and the (feature, kind) of each step. With steps, the part after every step is an output too,
    so one build measures them all."""
    from mtstudio.harness import mtlib
    from mtstudio.paths import REPO_ROOT
    from mtstudio.language.mt_names import mt_name
    name = mt_name(name, style='keep', prefix='Part', max_len=200)
    library = mtlib.library(Path(root) if root else REPO_ROOT / 'model_library') if any(row['kind'] == 'op' for row in spec['features']) else None
    out, current, tools, marks = Writer(geometry, spec.get('overall'), library), None, {}, []
    resolved = (geometry or {}).get('resolved') or {}
    for feature in spec['features']:
        kind = feature['kind']
        if feature['id'] in resolved:   # a sketch on a face: the face's plane as the build found it
            feature = {**feature, 'plane': resolved[feature['id']]}
        if kind == 'op':
            solid, how = out.op(feature, current, tools)
            if how != 'replace':
                tools[feature['id']] = ([solid], how)
            current = solid if how == 'replace' or current is None else out.combine(current, solid, how)
        elif kind in ('add', 'cut') and isinstance(feature['plane'], dict) and 'face_at' in feature['plane']:
            solid = out.on_face(feature, current)
            tools[feature['id']] = ([solid], kind)
            current = out.combine(current, solid, kind)
        elif kind in ('add', 'cut'):
            solid = out.placed(feature)
            tools[feature['id']] = ([solid], kind)
            current = out.combine(current, solid, kind)
        elif kind == 'hole':
            pieces = out.hole(feature)
            tools[feature['id']] = (pieces, 'cut')
            for piece in pieces:
                current = out.combine(current, piece, 'cut')
        elif kind in ('fillet', 'chamfer'):
            module, size = ('FilletEdges', 'radius') if kind == 'fillet' else ('ChamferEdges', 'distance')
            node = out.name(kind)
            points = ', '.join(out.point(point) for point in feature['edges'])
            out.add(f'module Geometry.Operations.{module} {node}; {node}.solid = {current}; {node}.{size} = {_mm(feature["size"])}; {node}.selector = "all"; {node}.at = [{points}];')
            current = f'{node}.solid'
        else:
            for source in feature['of']:
                pieces, how = tools[source]
                for piece in pieces:
                    for copy in out.copy(feature, piece):
                        current = out.combine(current, copy, how)
        marks.append((feature['id'], kind, current))
    summary = (spec.get('title') or name) + (f'. {note}' if note else '')
    body = '\n'.join('    ' + row for row in out.lines)
    ports = ''.join(f'    output Solid step{index} source steps.{ref};\n' for index, (_, _, ref) in enumerate(marks, 1)) if steps else f'    output Solid part source steps.{current};\n'
    text = (f'MT {name} {{\n  descriptor {{ usage Template; }}\n  about {{ summary "{summary.replace(chr(34), chr(39))}"; }}\n'
            f'  outputs {{\n{ports}  }}\n  parameters {{ }}\n  steps {{\n{body}\n  }}\n}}\n')
    return text, [(feature, kind) for feature, kind, _ in marks]
