"""Selecting what to build on, as a person does with the pointer: faces, edges, points, bodies, planes and profiles of the draft, each with
the reference MT and the part tools take, so an agent can name exactly what it works on.

    view_select(kind, facing, near, type, limit, show)

A face or an edge comes back as a `Pick(x mm, y mm, z mm, nx, ny, nz)`: a point on it and the outward direction there (for an edge, the
direction of a face beside it), the form MT writes for a picked face or edge (`fillet.at = [Pick(...)]`, a mate's face). A point comes back
as "x, y, z" in mm (part_probe, sketch points); a body, a plane or a profile by the name the part tools take (`feature`, `plane`, `sketch`).
Results are numbered M1, M2 ... and `show` draws those marks on a picture, which a person following in their 3D view also sees.
`view_person_selection` gives what the person picked in their window (faces, edges, points, bodies), in the same forms.
"""
from __future__ import annotations

import math
import re

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

KINDS = ('face', 'edge', 'point', 'body', 'plane', 'profile')
FACING = {'top': (0, 0, 1), 'bottom': (0, 0, -1), 'front': (0, -1, 0), 'back': (0, 1, 0), 'right': (1, 0, 0), 'left': (-1, 0, 0),
          '+z': (0, 0, 1), '-z': (0, 0, -1), '+y': (0, 1, 0), '-y': (0, -1, 0), '+x': (1, 0, 0), '-x': (-1, 0, 0)}
LIMIT = 40


def _r(value: float, digits: int = 3) -> float:
    return round(float(value), digits) + 0.0


def pick_text(point_mm, normal) -> str:
    x, y, z = (_r(v) for v in point_mm)
    nx, ny, nz = (_r(v, 4) for v in normal)
    return f'Pick({x:g} mm, {y:g} mm, {z:g} mm, {nx:g}, {ny:g}, {nz:g})'


def _point(text):
    if text in (None, '', []):
        return None
    values = text if isinstance(text, (list, tuple)) else re.findall(r'-?\d+(?:\.\d+)?', str(text))
    if len(values) != 3:
        raise ToolError(f'near is a point "x, y, z" in mm (got {text!r}).')
    return tuple(float(v) for v in values)


def _facing(text):
    if not text:
        return None
    key = str(text).strip().lower()
    if key in FACING:
        return FACING[key]
    values = re.findall(r'-?\d+(?:\.\d+)?', key)
    if len(values) == 3:
        length = math.sqrt(sum(float(v) ** 2 for v in values)) or 1.0
        return tuple(float(v) / length for v in values)
    raise ToolError(f'facing is top, bottom, front, back, left, right, +x ... or "nx, ny, nz" (got {text!r}).')


def _face_rows(solids) -> list[dict]:
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp, BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _unique_faces
    names = {GeomAbs_Plane: 'planar', GeomAbs_Cylinder: 'cylindrical', GeomAbs_Cone: 'conical', GeomAbs_Sphere: 'spherical'}
    rows = []
    for body, solid in enumerate(solids, start=1):
        for face in _unique_faces(solid):
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            centre = props.CentreOfMass()
            surface = BRep_Tool.Surface_s(face)
            projector = GeomAPI_ProjectPointOnSurf(centre, surface)
            if projector.NbPoints():
                u, v = projector.LowerDistanceParameters()
            else:
                adaptor = BRepAdaptor_Surface(face)
                u, v = (adaptor.FirstUParameter() + adaptor.LastUParameter()) / 2, (adaptor.FirstVParameter() + adaptor.LastVParameter()) / 2
            at, normal = gp_Pnt(), gp_Vec()
            BRepGProp_Face(face).Normal(u, v, at, normal)   # outward, the face's orientation applied
            if normal.Magnitude() < 1e-12:
                continue
            normal.Normalize()
            kind = BRepAdaptor_Surface(face).GetType()
            row = {'body': body, 'type': names.get(kind, 'curved'), 'area_mm2': _r(props.Mass() * 1e6, 2),
                   'at_mm': [_r(at.X() * 1000), _r(at.Y() * 1000), _r(at.Z() * 1000)], 'normal': [_r(normal.X(), 4), _r(normal.Y(), 4), _r(normal.Z(), 4)]}
            if kind == GeomAbs_Cylinder:
                row['radius_mm'] = _r(BRepAdaptor_Surface(face).Cylinder().Radius() * 1000)
            row['pick'] = pick_text(row['at_mm'], row['normal'])
            rows.append(row)
    return rows


def _edge_rows(solids) -> list[dict]:
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp, BRepGProp_Face
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _unique_edges
    rows = []
    for body, solid in enumerate(solids, start=1):
        faces_of = shape_ancestor_map()
        TopExp.MapShapesAndAncestors_s(solid, TopAbs_EDGE, TopAbs_FACE, faces_of)
        for edge in _unique_edges(solid):
            curve = BRepAdaptor_Curve(edge)
            middle = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
            props = GProp_GProps()
            BRepGProp.LinearProperties_s(edge, props)
            normal = (0.0, 0.0, 1.0)
            if faces_of.Contains(edge):   # the direction of a face beside it: what a click on that face near the edge gives
                face = occ_face(next(iter(faces_of.FindFromKey(edge))))
                u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
                at, vector = gp_Pnt(), gp_Vec()
                BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, at, vector)
                if vector.Magnitude() > 1e-12:
                    vector.Normalize()
                    normal = (vector.X(), vector.Y(), vector.Z())
            kind = curve.GetType()
            row = {'body': body, 'type': 'straight' if kind == GeomAbs_Line else 'circular' if kind == GeomAbs_Circle else 'curved',
                   'length_mm': _r(props.Mass() * 1000, 2), 'at_mm': [_r(middle.X() * 1000), _r(middle.Y() * 1000), _r(middle.Z() * 1000)]}
            if kind == GeomAbs_Line:
                d = curve.Line().Direction()
                row['direction'] = [_r(d.X(), 4), _r(d.Y(), 4), _r(d.Z(), 4)]
            elif kind == GeomAbs_Circle:
                circle = curve.Circle()
                c, d = circle.Location(), circle.Axis().Direction()
                row.update(radius_mm=_r(circle.Radius() * 1000), centre_mm=[_r(c.X() * 1000), _r(c.Y() * 1000), _r(c.Z() * 1000)], axis=[_r(d.X(), 4), _r(d.Y(), 4), _r(d.Z(), 4)])
            row['beside'] = [_r(v, 4) for v in normal]   # the direction of a face beside it (what facing= filters on)
            row['pick'] = pick_text(row['at_mm'], normal)
            rows.append(row)
    return rows


def _point_rows(solids) -> list[dict]:
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_vertex
    rows, seen = [], set()
    for body, solid in enumerate(solids, start=1):
        found = indexed_map_of_shape()
        TopExp.MapShapes_s(solid, TopAbs_VERTEX, found)
        for index in range(1, found.Extent() + 1):
            p = BRep_Tool.Pnt_s(occ_vertex(found.FindKey(index)))
            at = [_r(p.X() * 1000), _r(p.Y() * 1000), _r(p.Z() * 1000)]
            if tuple(at) in seen:
                continue
            seen.add(tuple(at))
            rows.append({'body': body, 'at_mm': at, 'point': f'{at[0]:g}, {at[1]:g}, {at[2]:g}'})
    return rows


def _module_rows(draft, kind: str) -> list[dict]:
    rows = []
    if kind == 'plane':
        rows += [{'name': name, 'what': f'the {name} plane through the origin'} for name in ('XY', 'XZ', 'YZ')]
    for module in getattr(draft, 'modules', []) or []:
        cls = str(module.get('class') or module.get('type') or '')
        name = str(module.get('name') or '')
        short = cls.rsplit('.', 1)[-1]
        if kind == 'plane' and 'Plane' in short:
            rows.append({'name': name, 'class': cls})
        elif kind == 'profile' and ('Sketch' in short or 'Profile' in short):
            rows.append({'name': name, 'class': cls})
    return rows


def _body_rows(context, solids) -> list[dict]:
    from mtstudio.harness import part_grade
    rows = []
    for body, solid in enumerate(solids, start=1):
        box = part_grade._box([solid])
        rows.append({'body': body, 'box_mm': {'x': [_r(box[0] * 1000, 2), _r(box[3] * 1000, 2)], 'y': [_r(box[1] * 1000, 2), _r(box[4] * 1000, 2)],
                                              'z': [_r(box[2] * 1000, 2), _r(box[5] * 1000, 2)]},
                     'at_mm': [_r((box[0] + box[3]) * 500), _r((box[1] + box[4]) * 500), _r((box[2] + box[5]) * 500)]})
    features = [str(m.get('name')) for m in (getattr(context.state.get('draft'), 'modules', []) or [])
                if any(word in str(m.get('class') or '') for word in ('Extrude', 'Revolve', 'Box', 'Cylinder', 'Join', 'Cut', 'Union', 'Sweep', 'Loft'))]
    if features:
        rows.append({'features': features, 'note': 'The modules that make or change bodies: name one as `feature` in part_pattern, part_mirror or part_join.'})
    return rows


def _select(context: ToolContext, kind='face', facing='', near='', type='', limit=12, show=False, source_path=''):   # noqa: A002  (the parameter name the model sends)
    from mtstudio.harness.part_tools import _draft_solids
    from mtstudio.harness.draft_tools import _draft
    from mtstudio.harness import studio_tools
    kind = str(kind or 'face').strip().lower().rstrip('s')
    kind = {'vertex': 'point', 'corner': 'point', 'solid': 'body', 'sketch': 'profile', 'datum': 'plane'}.get(kind, kind)
    if kind not in KINDS:
        raise ToolError(f'kind is one of {", ".join(KINDS)} (got {kind!r}).')
    draft = studio_tools.subject(context, source_path) if source_path or context.state.get('draft') is None else _draft(context)   # a saved file too (TL-004)
    limit = max(1, min(int(limit or 12), LIMIT))
    if kind in ('plane', 'profile'):
        rows = _module_rows(draft, kind)
        return result({'kind': kind, 'found': len(rows), 'items': rows[:limit],
                       'use': 'Give the name as `plane` (part_sketch, part_offset_plane, part_mirror) or `sketch` (part_extrude, part_cut).'},
                      [source('model', draft.source_path)])
    solids = _draft_solids(context, source_path)
    rows = {'face': _face_rows, 'edge': _edge_rows, 'point': _point_rows}[kind](solids) if kind != 'body' else _body_rows(context, solids)
    direction, centre = _facing(facing), _point(near)
    if direction and kind in ('face', 'edge'):
        rows = [row for row in rows if sum(a * b for a, b in zip(row.get('normal') or row.get('beside') or _normal_of(row), direction)) > 0.95]
    if type and kind in ('face', 'edge'):
        rows = [row for row in rows if str(type).lower() in row['type']]
    if centre:
        rows = sorted((row for row in rows if 'at_mm' in row), key=lambda row: math.dist(row['at_mm'], centre))
    elif kind == 'face':
        rows = sorted(rows, key=lambda row: -row['area_mm2'])   # the big faces first: what a person sketches on
    total, rows = len(rows), rows[:limit]
    marks = []
    for number, row in enumerate(rows, start=1):
        if 'at_mm' in row:
            row['mark'] = f'M{number}'
            marks.append(', '.join(f'{v:g}' for v in row['at_mm']))
    data = {'kind': kind, 'found': total, 'items': rows,
            'use': {'face': 'Write `pick` where MT takes a face (a Pick in a binding, a mate); sketch on it with an offset plane at its height.',
                    'edge': 'Write `pick` where MT takes an edge, such as a fillet or chamfer `at = [Pick(...)]`.',
                    'point': 'Give `point` to part_probe or as a sketch point.', 'body': 'Name a feature module as `feature`.'}.get(kind, '')}
    envelope = result(data, [source('model', draft.source_path)])
    if show and marks:   # the marks on a picture (a person following in their 3D view sees them too)
        from mtstudio.harness import tools
        look = tools.call('view.look', context, {'marks': marks, 'side': 'iso', **({'source_path': draft.source_path} if source_path else {})})
        if look.get('ok'):
            envelope['data']['picture'] = 'drawn: the marks M1, M2 ... are the items in order'
            for key in ('image', 'images'):
                if key in (look.get('data') or {}):
                    envelope['data'][key] = look['data'][key]
    return envelope


def _normal_of(row) -> list:
    return row.get('axis') or row.get('direction') or [0, 0, 0]


def _person_selection(context: ToolContext):
    """What the person picked in their Studio window, in the forms the tools take."""
    from mtstudio.studio import view_mirror
    seen = view_mirror.window()
    if not seen:
        raise ToolError('The Studio window is not sharing its view.', hint='The person turns on Follow agent in the 3D view toolbar.')
    picks = []
    for item in seen.get('picks') or []:
        row = {'kind': item.get('kind'), 'at_mm': item.get('at_mm')}
        if item.get('normal'):
            row['pick'] = pick_text(item['at_mm'], item['normal'])
        elif item.get('at_mm'):
            row['point'] = ', '.join(f'{v:g}' for v in item['at_mm'])
        if item.get('body'):
            row['body'] = item['body']
        picks.append(row)
    return result({'source_path': seen.get('source_path'), 'bodies': seen.get('selected') or [], 'picks': picks,
                   'note': 'Nothing picked yet: ask the person to click the face, edge or point they mean.' if not picks and not seen.get('selected') else ''},
                  [source('model', seen.get('source_path') or '')])


def register_all() -> None:
    register(Tool('view.select', 'Select faces, edges, points ...', 'Select what to build on, as a person does with the pointer: the faces, edges, points or bodies '
                  'of the draft (each with the reference MT takes: a face or edge as Pick(x mm, y mm, z mm, nx, ny, nz), a point as "x, y, z"), or its '
                  'planes and profiles by name. Narrow it with facing (top, front, +x ...), near (a point in mm, nearest first) and type (planar, '
                  'cylindrical, straight, circular). show draws the results as marks M1, M2 ... on a picture. Changes nothing.',
                  (Param('kind', 'string', 'face, edge, point, body, plane or profile', False, default='face'),
                   Param('facing', 'string', 'Only faces or edges whose direction is this: top, bottom, front, back, left, right, +x ... or "nx, ny, nz"', False, default=''),
                   Param('near', 'string', 'Nearest first to this point, "x, y, z" in mm', False, default=''),
                   Param('type', 'string', 'Only this type: planar, cylindrical, conical, straight, circular', False, default=''),
                   Param('limit', 'integer', 'At most this many (1 to 40)', False, default=12),
                   Param('show', 'boolean', 'Also draw them as marks on a picture', False, default=False),
                   Param('source_path', 'string', 'A saved model to select on instead of the open draft (optional)', False, default='')),
                  _select, access='read', returns='{kind, found, items: [{pick | point | name, at_mm, type, area_mm2 | length_mm, mark}]}',
                  example='view_select(kind="edge", facing="top", type="straight")'))
    register(Tool('view.person_selection', "What the person picked", 'What the person picked in their Studio window just now: faces and edges (as Pick(...) MT takes), '
                  'points and bodies. Use it when they say "this face", "here", "these edges", and to build on what they chose. Needs Follow agent on '
                  'in their 3D view. Changes nothing.', (), _person_selection, access='read', returns='{source_path, bodies, picks: [{kind, pick | point, at_mm}]}'))


register_all()
