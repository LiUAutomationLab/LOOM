"""Names for the faces and edges of a part, and placement in words (docs/harness/17, sections 3 and 4; phase 4: experiment B).

A face is named by the step that made it (face provenance: kernel.face_provenance) and the way it faces in the part's frame:
    base.top   base.bottom   base.front   walls.back   hole1.wall   base.round
The frame is the document's: z up, front is -y, back +y, left -x, right +x. Two faces of one step facing the same way are told apart by
where they are (base.top is the highest, base.top2 the next). An edge between two named flat faces is base.edge(top, front).

So a step can point at "base.top" or "base.edge(top, front)" instead of coordinates, and can place a point in words with no signs:
    {"on": "base.top", "back": 10, "right": 5}     10 mm toward the back and 5 to the right of the face's centre
The MT that is written keeps plain Picks (a point and the way the face points), with the name in a comment beside it.
"""
from __future__ import annotations

import math
from pathlib import Path

DIRECTIONS = {'top': (0, 0, 1), 'bottom': (0, 0, -1), 'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (-1, 0, 0), 'right': (1, 0, 0)}
OFFSETS = {'right': (1, 0, 0), 'left': (-1, 0, 0), 'back': (0, 1, 0), 'front': (0, -1, 0), 'up': (0, 0, 1), 'down': (0, 0, -1)}
# From a side of the face, as a drawing dimensions a feature: the axis, which end of the face's extent, and the way in from it.
FROM = {'from_left': (0, 'low', 1), 'from_right': (0, 'high', -1), 'from_front': (1, 'low', 1), 'from_back': (1, 'high', -1),
        'from_bottom': (2, 'low', 1), 'from_top': (2, 'high', -1)}
FACING = 0.999          # cos of the angle within which a flat face counts as facing one of the six ways


def _facing(normal) -> str:
    for word, axis in DIRECTIONS.items():
        if sum(a * b for a, b in zip(normal, axis)) > FACING:
            return word
    return 'side'


def _owner(path: str | None) -> str:
    parts = (path or '').split('.')
    return parts[1] if len(parts) > 1 else (parts[0] or 'part')


def steps_of(result: dict) -> set[str]:
    """The instance paths of the steps this build ran: whose names its faces may have."""
    return {str(row.get('instance_path') or '') for row in (result.get('wireframe') or {}).get('program_trace') or [] if isinstance(row, dict)}


def _own_path(path: str | None, steps: set[str] | None) -> str | None:
    """The step of this build that made the shape. The record of a shape has one name, and that may be the name of the same shape in another file
    (its `base` for our `block`): then the alike step of this build is meant."""
    if not path or not steps or path in steps:
        return path
    from mtstudio.kernel.face_provenance import alike_paths
    return next((other for other in alike_paths(path) if other in steps), path)


def name_faces(mesh, sources=None, steps=None) -> list[dict]:
    """Every face of one body: its name, the step that made it, its kind, a point inside it and the normal there (mm), its centre and area."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.face_provenance import _inside_point, _mesh_faces, face_sources
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    told = sources is not None      # kernel.named_faces: the step's whole path is kept
    sources = sources if told else face_sources(mesh)
    shape = build_shape(spec_of(mesh))
    faces = _mesh_faces(shape, len(sources))
    rows = []
    for face, source in zip(faces, sources):
        point, normal = _inside_point(face)
        if point is None:
            continue
        if face.Orientation() == TopAbs_REVERSED:   # the surface's normal turned to point out of the material
            normal = tuple(-c for c in normal)
        surface = BRepAdaptor_Surface(face, True)
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        centre = props.CentreOfMass()
        kind = surface.GetType()
        cylinder = {}
        if kind == GeomAbs_Plane:
            role = _facing(normal)
        elif kind == GeomAbs_Cylinder:
            axis = surface.Cylinder().Axis()
            location, direction = axis.Location(), axis.Direction()
            # the axis as a reference (docs/harness/22): a point on it, its direction (pointing up, right or back) and the radius, mm
            way = [direction.X(), direction.Y(), direction.Z()]
            if sum(way) < 0 or (abs(sum(way)) < 1e-9 and max(way, key=abs) < 0):
                way = [-c for c in way]
            cylinder = {'axis_point': [round(c * 1000, 4) for c in (location.X(), location.Y(), location.Z())],
                        'axis_dir': [round(c, 6) for c in way], 'radius': round(surface.Cylinder().Radius() * 1000, 4)}
            d = [point[0] - location.X(), point[1] - location.Y(), point[2] - location.Z()]
            along = sum(a * b for a, b in zip(d, (direction.X(), direction.Y(), direction.Z())))
            radial = [d[0] - along * direction.X(), d[1] - along * direction.Y(), d[2] - along * direction.Z()]
            role = 'wall' if sum(a * b for a, b in zip(radial, normal)) < 0 else 'round'   # material normal toward the axis: a hole's wall
        else:
            role = 'curved'
        box = Bnd_Box()
        BRepBndLib.Add_s(face, box)
        low, high = box.CornerMin(), box.CornerMax()
        middle = [round((a + b) / 2 * 1000, 4) for a, b in ((low.X(), high.X()), (low.Y(), high.Y()), (low.Z(), high.Z()))]
        span = {'low': [round(c * 1000, 4) for c in (low.X(), low.Y(), low.Z())], 'high': [round(c * 1000, 4) for c in (high.X(), high.Y(), high.Z())]}
        rows.append({'face': face, **({'path': (source or {}).get('path')} if told else {}), 'owner': _owner(_own_path((source or {}).get('path'), steps)), 'role': role, 'kind': 'flat' if kind == GeomAbs_Plane else role, 'middle': middle, **span,
                     'point': [round(c * 1000, 4) for c in point], 'normal': [round(c, 6) for c in normal],
                     'centre': [round(c * 1000, 4) for c in (centre.X(), centre.Y(), centre.Z())], 'area_mm2': round(props.Mass() * 1e6, 3),
                     **cylinder})
    groups: dict = {}
    for row in rows:
        groups.setdefault((row['owner'], row['role']), []).append(row)
    for (owner, role), members in groups.items():
        axis = DIRECTIONS.get(role)
        if axis:     # the one furthest the way it faces first: base.top is the highest top face
            members.sort(key=lambda row: (-sum(a * b for a, b in zip(row['centre'], axis)), -row['area_mm2']))
        else:
            members.sort(key=lambda row: (row['centre'][2], row['centre'][0], row['centre'][1]))
        for number, row in enumerate(members, 1):
            row['name'] = f'{owner}.{role}' + (str(number) if number > 1 else '')
    return rows


def name_edges(faces: list[dict]) -> list[dict]:
    """The straight edges where two named flat faces meet: base.edge(top, front), with the edge's middle and direction (mm)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    as_edge = getattr(TopoDS, 'Edge_s', None) or TopoDS.Edge
    flat = [row for row in faces if row['kind'] == 'flat']
    edges_of = []
    for row in flat:
        found, explorer = [], TopExp_Explorer(row['face'], TopAbs_EDGE)
        while explorer.More():
            found.append(as_edge(explorer.Current()))
            explorer.Next()
        edges_of.append(found)
    out, seen = [], set()
    for i, a in enumerate(flat):
        for j in range(i + 1, len(flat)):
            b = flat[j]
            for edge in edges_of[i]:
                if not any(edge.IsSame(other) for other in edges_of[j]):
                    continue
                curve = BRepAdaptor_Curve(edge)
                if curve.GetType() != GeomAbs_Line:
                    continue
                p, q = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
                first, second = sorted([a, b], key=lambda row: list(DIRECTIONS).index(row['role']) if row['role'] in DIRECTIONS else 9)
                owner = first['name'].split('.')[0]
                name = f"{owner}.edge({first['name'].split('.', 1)[1]}, {second['name'] if second['name'].split('.')[0] != owner else second['name'].split('.', 1)[1]})"
                if name in seen:
                    continue
                seen.add(name)
                start, end = [c * 1000 for c in (p.X(), p.Y(), p.Z())], [c * 1000 for c in (q.X(), q.Y(), q.Z())]
                length = math.dist(start, end)
                if length < 1e-6:
                    continue
                out.append({'name': name, 'point': [round((s + e) / 2, 4) for s, e in zip(start, end)],
                            'direction': [round((e - s) / length, 6) for s, e in zip(start, end)], 'length_mm': round(length, 3),
                            'faces': [first['name'], second['name']]})
    return out


def name_rims(faces: list[dict]) -> list[dict]:
    """The round edges where a round face or a hole's wall meets a named flat face: bore.rim(top), with the circle's centre, axis and
    radius (mm). A reference for fillets, chamfers and coaxial placement (docs/harness/22)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    as_edge = getattr(TopoDS, 'Edge_s', None) or TopoDS.Edge

    def edges(face):
        found, explorer = [], TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            found.append(as_edge(explorer.Current()))
            explorer.Next()
        return found
    flat = [(row, edges(row['face'])) for row in faces if row['kind'] == 'flat' and row['role'] in DIRECTIONS]
    out, seen = [], set()
    for row in faces:
        if row['role'] not in ('wall', 'round'):
            continue
        for edge in edges(row['face']):
            curve = BRepAdaptor_Curve(edge)
            if curve.GetType() != GeomAbs_Circle:
                continue
            other = next((face for face, found in flat if any(edge.IsSame(item) for item in found)), None)
            if other is None:
                continue
            owner = row['name'].rsplit('.', 1)[0]
            name = f"{owner}.rim({other['role']})"
            if name in seen:
                name = next(f"{owner}.rim({other['role']}){n}" for n in range(2, 99) if f"{owner}.rim({other['role']}){n}" not in seen)
            seen.add(name)
            circle = curve.Circle()
            centre, axis = circle.Location(), circle.Axis().Direction()
            out.append({'name': name, 'centre': [round(c * 1000, 4) for c in (centre.X(), centre.Y(), centre.Z())],
                        'axis': [round(c, 6) for c in (axis.X(), axis.Y(), axis.Z())], 'radius': round(circle.Radius() * 1000, 4),
                        'faces': [row['name'], other['name']]})
    return out


def describe(root, source_path: str, source: str) -> dict:
    """Build a model whose first output is the part; measure it as the grader does and name its faces and edges."""
    from mtstudio.harness import part_grade
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        result = evaluate_library_workspace(Path(root), {'source_path': source_path, 'source': source})
        measured = part_grade._measure_shapes(part_grade._output_shapes(result), result)
    except Exception as error:   # noqa: BLE001
        return {'measured': {'builds': False, 'error': f'{type(error).__name__}: {error}'[:400]}, 'faces': [], 'edges': []}
    meshes = [row for row in (result.get('wireframe') or {}).get('meshes') or [] if isinstance(row, dict)]
    faces, edges = [], []
    if measured.get('builds') and meshes:
        try:
            faces = name_faces(meshes[0], steps=steps_of(result))
            edges = name_edges(faces)
        except Exception:   # noqa: BLE001  (naming is a help: a part that cannot be named is still built)
            faces, edges = [], []
    try:
        rims = name_rims(faces) if faces else []
    except Exception:   # noqa: BLE001  (rims are a help too)
        rims = []
    plain = [{key: value for key, value in row.items() if key != 'face'} for row in faces]
    return {'measured': measured, 'faces': plain, 'edges': edges, 'rims': rims}


def pick_of(name: str, named: dict) -> str | None:
    """A face or edge name as the MT Pick a class takes: the point and the way the face points (or the edge runs)."""
    for row in named.get('faces', []):
        if row['name'] == name:
            p, n = row['point'], row['normal']
            return f'Pick({p[0]:g} mm, {p[1]:g} mm, {p[2]:g} mm, {n[0]:g}, {n[1]:g}, {n[2]:g})'
    for row in named.get('edges', []):
        if row['name'] == name:
            p, d = row['point'], row['direction']
            return f'Pick({p[0]:g} mm, {p[1]:g} mm, {p[2]:g} mm, {d[0]:g}, {d[1]:g}, {d[2]:g})'
    return None


def place(placement: dict, named: dict) -> dict:
    """{"on": face, "back": 10, ...} as a point {"x", "y", "z"} in mm: the middle of the face (of its extent, so a hole in it does not move
    it) moved by the offsets, each along its frame word. {"on": face, "from_left": 10, "from_front": 7.5} measures from the face's sides
    instead, as a drawing dimensions a hole (fourth round: cutters placed by coordinates the model worked out were beside the body)."""
    face = next((row for row in named.get('faces', []) if row['name'] == placement.get('on')), None)
    if face is None:
        raise ValueError(f'No face called {placement.get("on")}')
    point = list(face['middle'])
    for word, (axis, end, way) in FROM.items():
        if placement.get(word) is not None and face.get(end) is not None:
            point[axis] = face[end][axis] + way * float(placement[word])
    for word, axis in OFFSETS.items():
        amount = float(placement.get(word) or 0)
        point = [c + amount * a for c, a in zip(point, axis)]
    return {'x': round(point[0], 4), 'y': round(point[1], 4), 'z': round(point[2], 4)}


def report(named: dict, limit: int = 40) -> str:
    """The names a step may use, with where each is, in frame words."""
    lines = []
    for row in named.get('faces', [])[:limit]:
        if row.get('low'):
            where = ', '.join(f'{axis} {low:g}' if abs(high - low) < 1e-3 else f'{axis} {low:g} to {high:g}'
                              for axis, low, high in zip('xyz', row['low'], row['high']))
            lines.append(f"- {row['name']}: {row['kind']} face, {where}, {row['area_mm2']:g} mm2")
        else:
            where = ', '.join(f'{axis} {value:g}' for axis, value in zip('xyz', row['middle']))
            lines.append(f"- {row['name']}: {row['kind']} face, middle ({where}), {row['area_mm2']:g} mm2")
    edges = named.get('edges', [])
    if edges:
        lines.append('Edges: ' + '; '.join(f"{row['name']} ({row['length_mm']:g} mm)" for row in edges[:limit]))
    return '\n'.join(lines)
