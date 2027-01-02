"""P6 kernel operations for manage, plastic, mould and make.

    assignPlasticRule   a part names its plastic rule (Plastic > Mould); Mould check judges it by that rule, others by `default`
    faceAppearance      a colour on the faces nearest some points (Manage > Materials > Appearance); STEP and 3MF carry it per face
    (Bounding solid and Boundary fill are P1's Geometry.Solids classes; this package's copies were dropped when the packages merged)
    stockSize           the same box's sizes as properties of the part (Stock size, Stock thickness): the cost estimate and Nest read them
    revolvedRib         a rib on a round part from a profile in a plane through the axis (BRepFeat_MakeRevolutionForm)
    glueParts           a union of touching parts with Open CASCADE's glue option (BOPAlgo_GlueShift / GlueFull): faces that only touch are
                        shared, not intersected
    partingSurface      the run-off surface of a mould: the part's outline on the parting plane swept outward with a draft (BRepOffsetAPI_MakeDraft)
    coreCavity          a mould block around the part split at the parting plane into the core and the cavity (BOPAlgo_CellsBuilder)
    pcbFromGerber       a circuit board from its Gerber outline (Edge.Cuts), Excellon drill file and optional placement file
"""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import math
import re

from mtstudio.kernel.geometry_kernel import _routing

COLOURS = {'red': '#d23c32', 'green': '#3c9a4a', 'blue': '#2f6db5', 'yellow': '#e8c22a', 'orange': '#e27a26', 'black': '#202020', 'white': '#f4f4f4',
           'grey': '#8a8f94', 'gray': '#8a8f94', 'silver': '#c0c4c8', 'gold': '#c9a43a', 'brown': '#7a5230', 'purple': '#7b4fa0'}


def _unit(v, what='direction'):
    length = math.sqrt(sum(c * c for c in v))
    if length <= 1e-12:
        raise ValueError(f'{what} needs a nonzero vector')
    return [c / length for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _copy(solid):
    from mtstudio.kernel.geometry_kernel import _carry
    return _carry(dict(solid), solid)


# ---------------------------------------------------------------- plastic rule
def op_assign_plastic_rule(raw):
    from mtstudio.kernel.geometry_specs import optional_pack
    rule = str(raw.get('rule') or '').strip() or 'default'
    pack = optional_pack('plastic_rules.json')
    if rule not in pack:
        raise ValueError(f"No plastic rule called {rule!r}. Rules: {', '.join(pack)} (add one in Plastic > Mould > Plastic rules)")
    result = _copy(raw['solid'])
    if pack[rule].get('material'):
        from mtstudio.kernel.geometry_kernel import op_assign_material
        result = op_assign_material({'solid': result, 'material': pack[rule]['material']})
    result['properties'] = {**(raw['solid'].get('properties') or {}), 'Plastic rule': rule}
    return result


# ---------------------------------------------------------------- appearance per face
def colour_hex(text):
    value = str(text or '').strip().lower()
    value = COLOURS.get(value, value)
    if not re.fullmatch(r'#[0-9a-f]{6}', value):
        raise ValueError(f"colour must be #rrggbb or one of {', '.join(sorted(COLOURS))} (got {text!r})")
    return value


def op_face_appearance(raw):
    from mtstudio.kernel.geometry_kernel import _facing_of, _point, _select_faces, shape_of
    colour = colour_hex(raw.get('colour'))
    points, selector = [list(_point(p, 'at')) for p in raw.get('at') or []], str(raw.get('selector') or '').strip()
    if not points and not selector:
        raise ValueError('Appearance needs a point on each face to colour (at), or words that choose the faces (selector, such as all, planar or normal:+z)')
    ways = _facing_of(raw.get('at')) or [None] * len(points)
    chosen = _select_faces(shape_of(raw['solid']), selector, near=points, facing=ways)   # every point must name a face of this solid
    if selector:      # kept as a point inside each chosen face: it stays with the face when the part is turned
        points = [inside_face(face) for face in chosen]
        ways = [None] * len(points)
    result = _copy(raw['solid'])
    result['face_colours'] = [*(raw['solid'].get('face_colours') or []), *({'point': p, 'colour': colour, **({'facing': way} if way else {}), **({'inside': True} if selector else {})} for p, way in zip(points, ways))]
    return result


def inside_face(face):
    """A point of the face away from its edges, in metres (on a ring too, whose middle is not on it)."""
    from OCP.BOPTools import BOPTools_AlgoTools3D
    from OCP.gp import gp_Pnt, gp_Pnt2d
    from OCP.IntTools import IntTools_Context
    point = gp_Pnt()
    if BOPTools_AlgoTools3D.PointInFace_s(face, point, gp_Pnt2d(), IntTools_Context()) != 0:
        raise ValueError('A chosen face is too small or broken to colour. Name the others with points (at)')
    return [point.X(), point.Y(), point.Z()]


def moved_face_colours(records, trsf):
    """Face appearance records moved with their part: each point, and the way its face looks."""
    from OCP.gp import gp_Pnt, gp_Vec
    xyz = lambda item: [item.X(), item.Y(), item.Z()]
    unit = lambda vector: xyz(vector.Normalized()) if vector.Magnitude() > 1e-12 else xyz(vector)      # a scale must not stretch a direction
    return [{**record, 'point': xyz(gp_Pnt(*record['point'][:3]).Transformed(trsf)),
             **({'facing': unit(gp_Vec(*record['facing'][:3]).Transformed(trsf))} if record.get('facing') else {})} for record in records]


def _face_finder(faces):
    """point -> the face it lies on, or None. Only the faces whose box holds the point are measured: a part with a hundred finished faces is drawn at once."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    boxes = []
    for face in faces:
        box = Bnd_Box()
        BRepBndLib.Add_s(face, box)
        box.Enlarge(5e-6)
        boxes.append((box, face))

    def find(point):
        at = gp_Pnt(*point)
        vertex, best = BRepBuilderAPI_MakeVertex(at).Vertex(), (5e-6, None)      # a crumb of a face is looser than the rest
        for box, face in boxes:
            if not box.IsOut(at):
                measure = BRepExtrema_DistShapeShape(vertex, face)
                if measure.IsDone() and measure.Value() < best[0]:
                    best = (measure.Value(), face)
        return best[1]
    return find


def face_colour_map(shape, records, *, appearances=False):
    """[(face, '#rrggbb')] for an appearance record list: the face nearest each point, the last record winning."""
    from mtstudio.kernel.geometry_kernel import _nearest_shapes, _unique_faces
    found, faces = [], _unique_faces(shape) if records else []
    on_face = _face_finder(faces) if any(record.get('inside') for record in records or []) else None
    for record in records or []:
        try:
            face = (on_face(record['point']) if record.get('inside') else None) or _nearest_shapes(shape, faces, [record['point']], 'face', [record['facing']] if record.get('facing') else None)[0]
        except (ValueError, IndexError):
            continue
        found = [(f, c) for f, c in found if not f.IsSame(face)] + [(face, record if appearances else record['colour'])]
    return found


# ---------------------------------------------------------------- oriented bounding box
def oriented_box(shape, oriented=True):
    """(centre, [x, y, z axes], [half sizes]) of the smallest box around a shape: turned with it (Bnd_OBB), or along the model axes."""
    from OCP.Bnd import Bnd_Box, Bnd_OBB
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    if not oriented:
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        lo_hi = bbox_limits(box)
        return [(lo_hi[i] + lo_hi[i + 3]) / 2 for i in range(3)], [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]], [(lo_hi[i + 3] - lo_hi[i]) / 2 for i in range(3)]
    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(shape, obb, False, True, False)
    c = obb.Center()
    axes = [[d.X(), d.Y(), d.Z()] for d in (obb.XDirection(), obb.YDirection(), obb.ZDirection())]
    half = [obb.XHSize(), obb.YHSize(), obb.ZHSize()]
    order = sorted(range(3), key=lambda i: -half[i])   # longest first: x is the length, z the thickness
    axes, half = [axes[i] for i in order], [half[i] for i in order]
    if _dot(_cross(axes[0], axes[1]), axes[2]) < 0:
        axes[2] = [-v for v in axes[2]]
    return [c.X(), c.Y(), c.Z()], axes, half


def stock_mm(shape, oriented=True, margin=0.0):
    """The stock a part is cut from, in millimetres, longest first."""
    _, _, half = oriented_box(shape, oriented)
    return [round((2 * h + 2 * margin) * 1000, 3) for h in half]


def _make_frame_box(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    c, (x, y, z), half = s['centre'], s['axes'], s['half']
    corner = [c[i] - half[0] * x[i] - half[1] * y[i] - half[2] * z[i] for i in range(3)]
    return BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*z), gp_Dir(*x)), 2 * half[0], 2 * half[1], 2 * half[2]).Shape()


def _kind(raw):
    kind = str(raw.get('kind') or 'oriented').strip().lower()
    if kind not in ('oriented', 'axis'):
        raise ValueError('kind must be oriented (the smallest box, turned with the part) or axis (along the model axes)')
    return kind == 'oriented'


def op_bounding_solid(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid, shape_of
    margin = _num(raw.get('margin', 0.0), 'margin', nonnegative=True)
    centre, axes, half = oriented_box(shape_of(raw['solid']), _kind(raw))
    half = [h + margin for h in half]
    if min(half) <= 1e-9:
        raise ValueError('The solid is flat in one direction: its bounding box has no volume')
    result = native_solid({'op': 'p6_frame_box', 'centre': centre, 'axes': axes, 'half': half})
    size = ' x '.join(f'{2 * h * 1000:g}' for h in half)
    result['properties'] = {'Stock size': f'{size} mm'}
    return result


def op_stock_size(raw):
    from mtstudio.kernel.geometry_kernel import _num, shape_of
    margin = _num(raw.get('margin', 0.0), 'margin', nonnegative=True)
    size = stock_mm(shape_of(raw['solid']), _kind(raw), margin)
    result = _copy(raw['solid'])
    result['properties'] = {**(raw['solid'].get('properties') or {}), 'Stock size': ' x '.join(f'{v:g}' for v in size) + ' mm', 'Stock thickness': f'{size[2]:g} mm'}
    return result


# ---------------------------------------------------------------- revolved rib
def op_revolved_rib(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, _point, native_solid, spec_of
    start, end = _line(raw['axis'])
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(points) < 2:
        raise ValueError('A revolved rib needs at least two points: the open edge of the rib, from the part to the part, in a plane through the axis')
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    axis = _unit([e - s for s, e in zip(start, end)], 'axis')
    away = max(points, key=lambda p: math.sqrt(sum(c * c for c in _cross([a - b for a, b in zip(p, start)], axis))))
    radial = [a - b for a, b in zip(away, start)]
    radial = [r - _dot(radial, axis) * a for r, a in zip(radial, axis)]
    normal = _unit(_cross(axis, radial), 'rib plane (every point lies on the axis)')
    for p in points:
        if abs(_dot([a - b for a, b in zip(p, start)], normal)) > 1e-6:
            raise ValueError('Every point of a revolved rib must lie in one plane through the axis')
    spec = {'op': 'p6_revolved_rib', 'solid': spec_of(raw['solid']), 'points': points, 'origin': list(start), 'axis': axis, 'normal': normal, 'thickness': thickness}
    return _carry(native_solid(spec), raw['solid'])


def _make_revolved_rib(s):
    """BRepFeat_MakeRevolutionForm, worked in millimetres (in metres its tolerances refuse a rib it makes at once in millimetres). The plane's normal n
    decides the side of the profile the material goes to (n x the profile's direction): it is turned so that side faces the part."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeVertex, BRepBuilderAPI_Transform
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepFeat import BRepFeat_MakeRevolutionForm
    from OCP.Geom import Geom_Plane
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    # worked about the axis's start as the origin (away from it the same rib fails) and in millimetres
    shift, up, down, back = gp_Trsf(), gp_Trsf(), gp_Trsf(), gp_Trsf()
    shift.SetTranslation(gp_Vec(*[-c for c in s['origin']]))
    up.SetScale(gp_Pnt(0, 0, 0), 1000.0)
    down.SetScale(gp_Pnt(0, 0, 0), 0.001)
    back.SetTranslation(gp_Vec(*s['origin']))
    base = moved_shape(BRepBuilderAPI_Transform(build_shape(s['solid']), shift, True).Shape(), up)
    points = [[(c - o) * 1000 for c, o in zip(p, s['origin'])] for p in s['points']]
    origin = [0.0, 0.0, 0.0]
    d = _unit([b - a for a, b in zip(points[0], points[-1])], 'rib profile')
    middle = [(a + b) / 2 for a, b in zip(points[0], points[-1])]
    side = _cross(s['normal'], d)

    def gap(sign):
        probe = BRepBuilderAPI_MakeVertex(gp_Pnt(*[m + sign * 0.5 * c for m, c in zip(middle, side)])).Vertex()
        distance = BRepExtrema_DistShapeShape(probe, base)
        return distance.Value() if distance.IsDone() else math.inf
    normal = s['normal'] if gap(1.0) <= gap(-1.0) else [-c for c in s['normal']]
    polygon = BRepBuilderAPI_MakePolygon()
    for p in points:
        polygon.Add(gp_Pnt(*p))
    half = s['thickness'] * 1000 / 2
    feature = BRepFeat_MakeRevolutionForm(base, polygon.Wire(), Geom_Plane(gp_Pln(gp_Pnt(*origin), gp_Dir(*normal))),
                                          gp_Ax1(gp_Pnt(*origin), gp_Dir(*s['axis'])), half, half, 1, True)
    feature.Perform()
    if not feature.IsDone():
        raise ValueError('The revolved rib could not be made: its profile must run from the part to the part, in a plane through the axis')
    return _single_solid(moved_shape(BRepBuilderAPI_Transform(feature.Shape(), down, True).Shape(), back), 'Revolved rib')


# ---------------------------------------------------------------- glue
GLUES = ('shift', 'full')


def op_glue_parts(raw):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    glue = str(raw.get('glue') or 'shift').strip().lower()
    if glue not in GLUES:
        raise ValueError('glue must be shift (parts whose faces touch or overlap a little) or full (faces that coincide exactly)')
    tools = [spec_of(t) for t in raw.get('tools') or []]
    if not tools:
        raise ValueError('Glue needs the parts to glue to the target (tools)')
    return _carry(native_solid({'op': 'p6_glue', 'target': spec_of(raw['target']), 'tools': tools, 'glue': glue}), raw['target'])


def _make_glue(s):
    from OCP.BOPAlgo import BOPAlgo_GlueFull, BOPAlgo_GlueShift
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(build_shape(s['target']))
    for spec in s['tools']:
        tools.Append(build_shape(spec))
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    tune(fuse, BOPAlgo_GlueShift if s['glue'] == 'shift' else BOPAlgo_GlueFull)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('Glue failed in Open CASCADE: the parts may overlap more than they touch (use Boolean union)')
    unify = ShapeUpgrade_UnifySameDomain(fuse.Shape(), True, True, True)
    unify.Build()
    return _single_solid(unify.Shape(), 'Glue (the parts must touch)')


# ---------------------------------------------------------------- mould: parting surface, core and cavity, boundary fill
def _plane(raw):
    origin = [float(c) for c in raw['plane']['origin']]
    return origin, _unit([float(c) for c in raw['plane']['normal']], 'parting plane')


def _section_wire(shape, origin, normal):
    """The outer outline where the parting plane cuts the part: the longest closed wire of the section."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.occ_compat import hsequence_of_shape
    section = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(*origin), gp_Dir(*normal)))
    section.Build()
    edges = hsequence_of_shape()
    explorer = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
    while explorer.More():
        edges.Append(explorer.Current())
        explorer.Next()
    if edges.Length() == 0:
        raise ValueError('The parting plane does not cut the part: put it through the part, across the pull direction')
    wires = ShapeAnalysis_FreeBounds.ConnectEdgesToWires_s(edges, 1e-6, False)
    best, best_length = None, 0.0
    for i in range(1, wires.Length() + 1):
        props = GProp_GProps()
        BRepGProp.LinearProperties_s(wires.Value(i), props)
        if props.Mass() > best_length:
            best, best_length = wires.Value(i), props.Mass()
    return best


def op_parting_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num, build_shape, spec_of
    origin, normal = _plane(raw)
    if raw.get('curve'):
        return _parting_along(raw, normal)
    if not raw.get('solid'):
        raise ValueError('Give the moulded part, or the parting line itself as curve')
    angle = _num(raw.get('angle', 0.0), 'angle')
    if not 0 <= angle < math.radians(80):
        raise ValueError('angle is the draft of the surface: 0 to under 80 degrees')
    length = _num(raw['length'], 'length', positive=True)
    mode = str(raw.get('mode') or 'runoff').strip().lower()
    if mode not in ('runoff', 'draft'):
        raise ValueError('mode must be runoff (outward along the parting plane) or draft (along the pull direction, tapered by the angle)')
    spec = {'op': 'p6_parting', 'solid': spec_of(raw['solid']), 'origin': origin, 'normal': normal, 'angle': angle, 'length': length, 'mode': mode}
    shape = build_shape(spec)
    mesh = shell_mesh(shape)
    mesh.update({'representation': 'parting surface', 'build': spec, 'surface_spec': {'kind': 'body sheet', 'build': spec}})
    return {'surface': mesh}


def _parting_along(raw, normal):
    """The run-off from a parting line in space, such as the one Draft curve finds on a curved part."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe, make
    if str(raw.get('mode') or 'runoff').strip().lower() != 'runoff':
        raise ValueError('From a parting line the surface runs outward: mode is runoff')
    return {'surface': make({'kind': 'parting run-off', 'curve': curve_recipe(raw['curve']), 'normal': list(normal), 'angle': _num(raw.get('angle', 0.0), 'angle'),
                             'length': _num(raw['length'], 'length', positive=True), 'across': bool(raw.get('across'))}, 'parting surface')}


def _make_parting(s):
    """The part's outline on the parting plane swept outward, a draft angle off the plane: BRepOffsetAPI_MakeDraft along each outward direction
    is the sweep of the outline wire along the plane, so the wire is offset in the plane instead and the two are ruled together (a draft of 0
    is a flat skirt; a draft tilts it toward the normal)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset, BRepOffsetAPI_ThruSections
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import occ_wire
    from mtstudio.kernel.offset_safe import SafeOffset
    wire = occ_wire(_section_wire(build_shape(s['solid']), s['origin'], s['normal']))
    if s.get('mode') == 'draft':   # the shut-off wall: the parting line swept along the pull direction, tapered outward by the draft
        from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeDraft
        from OCP.gp import gp_Dir
        draft = BRepOffsetAPI_MakeDraft(wire, gp_Dir(*s['normal']), s['angle'])
        draft.Perform(s['length'])
        if not draft.IsDone():
            raise ValueError('The draft surface could not be swept from the parting line')
        return draft.Shape()
    offset = SafeOffset(wire, GeomAbs_Arc, False)
    offset.Perform(s['length'] * math.cos(s['angle']))
    if not offset.IsDone():
        raise ValueError('The run-off surface could not be offset from the parting line')
    outer = offset.Shape()
    lift = gp_Trsf()
    lift.SetTranslation(gp_Vec(*[c * s['length'] * math.sin(s['angle']) for c in s['normal']]))
    outer = moved_shape(outer, lift)
    loft = BRepOffsetAPI_ThruSections(False, True)
    loft.AddWire(occ_wire(wire))
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    explorer = TopExp_Explorer(outer, TopAbs_WIRE)
    loft.AddWire(occ_wire(explorer.Current()))
    loft.Build()
    return loft.Shape()


def shell_mesh(shape):
    """A preview mesh of every face of a shape, as a Surface value."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.kernel_options import triangulate
    triangulate(shape, 0.0005, 0.2)
    vertices, triangles, area = [], [], 0.0
    faces = _unique_faces(shape)
    for face in faces:
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        area += props.Mass()
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        offset = len(vertices)
        for i in range(1, mesh.NbNodes() + 1):
            p = mesh.Node(i).Transformed(location.Transformation())
            vertices.append([p.X(), p.Y(), p.Z()])
        triangles += [[v - 1 + offset for v in mesh.Triangle(i).Get()] for i in range(1, mesh.NbTriangles() + 1)]
    if not triangles:
        raise ValueError('The surface has no faces')
    xs, ys, zs = zip(*vertices)
    from importlib.metadata import version
    return {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'), 'status': 'valid', 'valid': True, 'kind': 'native face', 'closed': False, 'face_count': len(faces), 'area': area,
            'bounds': [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)], 'vertices': vertices, 'triangles': triangles}


def op_core_cavity(raw):
    from mtstudio.kernel.geometry_kernel import _num, build_shape, native_solid, spec_of
    origin, normal = _plane(raw)
    margin = _num(raw['margin'], 'margin', positive=True)
    common = {'solid': spec_of(raw['solid']), 'origin': origin, 'normal': normal, 'margin': margin}
    core = native_solid({'op': 'p6_mould_half', 'side': 'core', **common})
    cavity = native_solid({'op': 'p6_mould_half', 'side': 'cavity', **common})
    part = build_shape(common['solid'])      # the two halves and the part fill the block, or the mould is wrong (audit TR-140)
    block, body = _centre(_mould_block(part, normal, margin))[0], _centre(part)[0]
    if abs(block - core['volume'] - cavity['volume'] - body) > 1e-4 * body + 1e-6 * block:
        raise ValueError(f"The mould halves and the part do not fill the block ({(block - core['volume'] - cavity['volume'] - body) * 1e9:.1f} mm3 is missing or double): "
                         'check the part for faults, or move the parting plane')
    for half, name in ((core, 'Core'), (cavity, 'Cavity')):
        half['properties'] = {'Mould half': name}
    return {'core': core, 'cavity': cavity}


def _mould_block(part, normal, margin, at=None):
    """A block around the part, its sides along the parting plane's normal, `margin` clear on every side. With `at`, the parting plane's place along the
    normal: the block cut there, ((the part under it, the part over it), a direction along the block's side); None for a side with nothing."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    helper = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
    x = _unit(_cross(helper, normal))
    y = _cross(normal, x)
    from mtstudio.kernel.geometry_sheet import _vertex_points
    points = _vertex_points(part)
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(part, box, False, False)
    lo = bbox_limits(box)
    corners = [[lo[0 + 3 * i], lo[1 + 3 * j], lo[2 + 3 * k]] for i in (0, 1) for j in (0, 1) for k in (0, 1)] + points
    spans = [(min(_dot(p, a) for p in corners) - margin, max(_dot(p, a) for p in corners) + margin) for a in (x, y, normal)]

    def block(low, high):
        if high - low <= 1e-7:
            return None
        corner = [spans[0][0] * x[i] + spans[1][0] * y[i] + low * normal[i] for i in range(3)]
        return BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*normal), gp_Dir(*x)), *[hi - lo_ for lo_, hi in spans[:2]], high - low).Shape()
    bottom, top = spans[2]
    if at is None:
        return block(bottom, top)
    return (block(bottom, min(at, top)), block(max(at, bottom), top)), x


def _mould_parts(part, box, along):
    """A part of the mould block with the part taken out: (the pieces that reach the block's side, the pieces closed in by the part)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.occ_compat import occ_solid
    cut = BRepAlgoAPI_Cut(box, part)
    if not cut.IsDone():
        raise ValueError('The part could not be taken out of the mould block')
    side = _span(box, along)[0]
    outer, plugs, explorer = [], [], TopExp_Explorer(cut.Shape(), TopAbs_SOLID)
    while explorer.More():
        piece = occ_solid(explorer.Current())
        (outer if _span(piece, along)[0] <= side + 1e-7 else plugs).append(piece)
        explorer.Next()
    return outer, plugs


def _make_mould_half(s):
    """The block cut at the parting plane, less the part. The cavity is the side the plane's normal points to, the core the other. A piece the part closes
    in on its own side (the inside of an open box below a plane through its walls) is held by nothing there: it goes with the other half, which
    it stands on. (Until 2026-12-13 the halves were picked from cells by whether a cell's centre lies in the part; the centre of a box wall lies
    in the hollow, so the walls stayed in the mould: audit TR-140.)"""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    part = build_shape(s['solid'])
    boxes, along = _mould_block(part, s['normal'], s['margin'], _dot(s['origin'], s['normal']))
    cavity = s['side'] == 'cavity'
    if boxes[cavity] is None or boxes[not cavity] is None:
        raise ValueError(f"The parting plane leaves no {'cavity' if boxes[1] is None else 'core'}: put it through the part or at its edge")
    (outer, closed_in), (_, plugs) = _mould_parts(part, boxes[cavity], along), _mould_parts(part, boxes[not cavity], along)
    if not outer:
        raise ValueError(f"The parting plane leaves no {s['side']}: put it through the part or at its edge")
    pieces = outer + plugs
    if len(pieces) == 1:
        shape = pieces[0]
    else:
        first, rest = list_of_shape(), list_of_shape()
        for number, piece in enumerate(pieces):
            (first if number == 0 else rest).Append(piece)
        fuse = BRepAlgoAPI_Fuse()
        fuse.SetArguments(first)
        fuse.SetTools(rest)
        fuse.Build()
        shape = fuse.Shape()
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)      # also where the part only touches a half: its outline is no edge of the mould
    unify.Build()
    shape = unify.Shape()
    try:
        return _single_solid(shape, s['side'].capitalize())
    except ValueError as error:
        if 'separate solids' not in str(error):
            raise
        raise ValueError(f"The {s['side']} comes out in separate pieces: the part closes in a space that neither half of the mould reaches "
                         '(a hollow inside it, or one that opens away from the parting plane)') from error


def _centre(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    c = props.CentreOfMass()
    return props.Mass(), [c.X(), c.Y(), c.Z()]


def op_boundary_fill(raw):
    from mtstudio.kernel.geometry_kernel import _point, native_solid, spec_of
    pieces = [spec_of(s) for s in raw.get('solids') or []]
    surfaces = [s['build'] for s in raw.get('surfaces') or [] if isinstance(s, dict) and s.get('build')]
    if len(pieces) + len(surfaces) < 1:
        raise ValueError('Boundary fill needs the solids (and surfaces) whose faces close the volume')
    return native_solid({'op': 'p6_boundary_fill', 'pieces': pieces + surfaces, 'at': list(_point(raw['at'], 'at'))})


def _make_boundary_fill(s):
    from OCP.BOPAlgo import BOPAlgo_MakerVolume
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_FACE, TopAbs_IN, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import list_of_shape, occ_solid
    faces = list_of_shape()
    for spec in s['pieces']:
        explorer = TopExp_Explorer(build_shape(spec), TopAbs_FACE)
        while explorer.More():
            faces.Append(explorer.Current())
            explorer.Next()
    maker = BOPAlgo_MakerVolume()
    maker.SetArguments(faces)
    maker.SetIntersect(True)
    maker.Perform()
    if maker.HasErrors():
        raise ValueError('Open CASCADE could not build volumes from these faces')
    best = None
    explorer = TopExp_Explorer(maker.Shape(), TopAbs_SOLID)
    while explorer.More():
        cell = occ_solid(explorer.Current())
        explorer.Next()
        if BRepClass3d_SolidClassifier(cell, gp_Pnt(*s['at']), 1e-7).State() == TopAbs_IN:
            volume = _centre(cell)[0]
            if best is None or volume < best[0]:
                best = (volume, cell)
    if best is None:
        where = ', '.join(f'{c * 1000:g}' for c in s['at'])
        raise ValueError(f'No closed volume between these faces holds the point ({where}) mm')
    return best[1]


# ---------------------------------------------------------------- circuit board from Gerber
def _library_file(text, suffixes, what):
    from pathlib import Path
    from mtstudio.kernel import geometry_kernel as gk
    text = str(text or '').strip().replace('\\', '/')
    if not text or text.startswith('/') or ':' in text or '..' in Path(text).parts:
        raise ValueError(f'The {what} path must be relative to the model library, for example "User Library/Boards/board-Edge_Cuts.gbr"')
    path = (gk.STEP_ROOT / text).resolve()
    if gk.STEP_ROOT.resolve() not in path.parents:
        raise ValueError(f'The {what} path must stay inside the model library')
    if path.suffix.lower() not in suffixes:
        raise ValueError(f"The {what} must be a {', '.join(suffixes)} file")
    if not path.is_file():
        raise ValueError(f'{what} not found in the model library: {text}')
    return path


GERBER = ('.gbr', '.gko', '.gm1', '.gml', '.gbo', '.ger', '.txt')
DRILL = ('.drl', '.xln', '.txt', '.exc')


def parse_gerber(text):
    """Line and arc segments (millimetres) of a Gerber RS-274X file: [('line', a, b) | ('arc', a, b, centre, clockwise)]."""
    decimals, scale, mode, quadrant = 6, 1.0, 'G01', 'multi'
    x = y = 0.0
    segments = []
    found = re.search(r'%FS[LT]?[AI]?X(\d)(\d)Y(\d)(\d)\*%', text)
    if found:
        decimals = int(found[2])
    if re.search(r'%MOIN\*%', text):
        scale = 25.4
    for block in re.split(r'\*', re.sub(r'%[^%]*%', '', text)):
        block = block.strip()
        if not block:
            continue
        for code in re.findall(r'G0?([1-3]|7[45])(?!\d)', block):
            if code in ('1', '2', '3'):
                mode = 'G0' + code
            else:
                quadrant = 'multi' if code == '75' else 'single'
        coords = dict((k, int(v) / 10 ** decimals * scale) for k, v in re.findall(r'([XYIJ])([+-]?\d+)', block))
        op = re.search(r'D0?([123])(?!\d)', block)
        if not coords and not op:
            continue
        nx, ny = coords.get('X', x), coords.get('Y', y)
        if op and op[1] == '1':
            if mode == 'G01':
                if math.dist((x, y), (nx, ny)) > 1e-9:
                    segments.append(('line', (x, y), (nx, ny)))
            else:
                centre = (x + coords.get('I', 0.0), y + coords.get('J', 0.0))
                segments.append(('arc', (x, y), (nx, ny), centre, mode == 'G02'))
        x, y = nx, ny
    if not segments:
        raise ValueError('The Gerber file has no drawn outline (D01 strokes): give the board outline layer (Edge.Cuts, GKO or GM1)')
    return segments


def loops_of(segments, tolerance=1e-3):
    """Chain segments end to end into closed loops (millimetres)."""
    left, loops = list(segments), []
    while left:
        loop = [left.pop(0)]
        start = loop[0][1]
        while math.dist(loop[-1][2], start) > tolerance:
            end = loop[-1][2]
            for i, seg in enumerate(left):
                if math.dist(seg[1], end) <= tolerance:
                    loop.append(left.pop(i))
                    break
                if math.dist(seg[2], end) <= tolerance:
                    seg = left.pop(i)
                    loop.append(('line', seg[2], seg[1]) if seg[0] == 'line' else ('arc', seg[2], seg[1], seg[3], not seg[4]))
                    break
            else:
                raise ValueError(f'The board outline is not closed near ({end[0]:.3f}, {end[1]:.3f}) mm')
        loops.append(loop)
    return loops


def parse_drill(text):
    """[(x, y, diameter)] in millimetres from an Excellon drill file."""
    scale = 25.4 if re.search(r'^\s*INCH', text, re.M) else 1.0
    tools, current, holes = {}, None, []
    found = re.search(r'(METRIC|INCH)\s*,\s*(?:[LT]Z\s*,\s*)?(0+)\.(0+)', text)
    places = len(found[3]) if found else None
    for line in text.splitlines():
        line = line.strip()
        tool = re.fullmatch(r'T(\d+)C([\d.]+).*', line)
        if tool:
            tools[int(tool[1])] = float(tool[2]) * scale
            continue
        pick = re.fullmatch(r'T(\d+)', line)
        if pick:
            current = int(pick[1])
            continue
        hit = re.fullmatch(r'X([+-]?[\d.]+)Y([+-]?[\d.]+)', line)
        if hit and current in tools:
            def value(v):
                if '.' in v:
                    return float(v) * scale
                return int(v) / 10 ** (places if places is not None else (3 if scale == 1.0 else 4)) * scale
            holes.append((value(hit[1]), value(hit[2]), tools[current]))
    return holes


def parse_placement(text):
    """[(ref, x, y, side, sx, sy, height)] from a KiCad-style placement CSV (Ref, PosX, PosY, Side; optional SizeX, SizeY, Height), millimetres."""
    import csv
    import io
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        lower = {k.strip().lower(): (v or '').strip() for k, v in row.items() if k}
        try:
            rows.append((lower.get('ref', ''), float(lower['posx']), float(lower['posy']), lower.get('side', 'top').lower(),
                         float(lower.get('sizex') or 3), float(lower.get('sizey') or 3), float(lower.get('height') or 2)))
        except (KeyError, ValueError):
            continue
    return rows


def op_pcb(raw):
    import hashlib
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    outline = _library_file(raw['path'], GERBER, 'Gerber outline')
    thickness = _num(raw.get('thickness', 0.0016), 'thickness', positive=True)
    text = outline.read_text(encoding='utf-8', errors='replace')
    loops = loops_of(parse_gerber(text))
    holes = parse_drill(_library_file(raw['drills'], DRILL, 'drill file').read_text(encoding='utf-8', errors='replace')) if str(raw.get('drills') or '').strip() else []
    parts = parse_placement(_library_file(raw['placement'], ('.csv', '.pos'), 'placement file').read_text(encoding='utf-8', errors='replace')) if str(raw.get('placement') or '').strip() else []
    spec = {'op': 'p6_pcb', 'loops': [[list(map(list, seg[1:4])) + ([seg[4]] if seg[0] == 'arc' else []) for seg in loop] for loop in loops],
            'holes': [list(h) for h in holes], 'parts': [list(p[1:]) for p in parts], 'thickness': thickness,
            'sha': hashlib.sha256(text.encode()).hexdigest()[:16]}
    result = native_solid(spec)
    result['properties'] = {'Board': f'{outline.name}, {len(holes)} holes, {len(parts)} parts', 'Board thickness': f'{thickness * 1000:g} mm',
                            'Board size': ' x '.join(f'{v:g}' for v in _extent_mm(loops)) + ' mm'}
    return result


def _loop_area(loop):
    area = 0.0
    for seg in loop:
        (x0, y0), (x1, y1) = seg[1], seg[2]
        area += x0 * y1 - x1 * y0
    return area / 2


def _extent_mm(loops):
    xs = [p[0] for loop in loops for seg in loop for p in (seg[1], seg[2])]
    ys = [p[1] for loop in loops for seg in loop for p in (seg[1], seg[2])]
    return [round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3)]


def _make_pcb(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid
    mm = 0.001
    wires = []
    for loop in s['loops']:
        wire = BRepBuilderAPI_MakeWire()
        for seg in loop:
            a, b = gp_Pnt(seg[0][0] * mm, seg[0][1] * mm, 0), gp_Pnt(seg[1][0] * mm, seg[1][1] * mm, 0)
            if len(seg) == 4 and math.dist(seg[0], seg[1]) < 1e-6:   # a whole circle (G75, start and end alike)
                from OCP.gp import gp_Circ
                (cx, cy), r = seg[2], math.dist(seg[0], seg[2])
                wire.Add(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx * mm, cy * mm, 0), gp_Dir(0, 0, 1)), r * mm)).Edge())
            elif len(seg) == 4:   # an arc: centre and direction; its middle point picks the way round
                (cx, cy), clockwise = seg[2], seg[3]
                r = math.dist(seg[0], (cx, cy))
                t0, t1 = math.atan2(seg[0][1] - cy, seg[0][0] - cx), math.atan2(seg[1][1] - cy, seg[1][0] - cx)
                sweep = (t1 - t0) % (2 * math.pi) if not clockwise else -((t0 - t1) % (2 * math.pi))
                if abs(sweep) < 1e-9:
                    sweep = -2 * math.pi if clockwise else 2 * math.pi
                tm = t0 + sweep / 2
                m = gp_Pnt((cx + r * math.cos(tm)) * mm, (cy + r * math.sin(tm)) * mm, 0)
                wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(a, m, b).Value()).Edge())
            else:
                wire.Add(BRepBuilderAPI_MakeEdge(a, b).Edge())
        wires.append(wire.Wire())

    def area(w):
        face = BRepBuilderAPI_MakeFace(w, True).Face()
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        return props.Mass()
    order = sorted(range(len(wires)), key=lambda i: -area(wires[i]))
    t = s['thickness']
    board = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wires[order[0]], True).Face(), gp_Vec(0, 0, t)).Shape()
    for i in order[1:]:   # inner loops of the outline layer are cut-outs
        cutout = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wires[i], True).Face(), gp_Vec(0, 0, 3 * t)).Shape()
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Trsf
        down = gp_Trsf()
        down.SetTranslation(gp_Vec(0, 0, -t))
        board = tuned_boolean(BRepAlgoAPI_Cut, board, moved_shape(cutout, down)).Shape()
    for x, y, diameter in s['holes']:
        drill = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x * mm, y * mm, -t), gp_Dir(0, 0, 1)), diameter * mm / 2, 3 * t).Shape()
        board = tuned_boolean(BRepAlgoAPI_Cut, board, drill).Shape()
    for x, y, side, sx, sy, height in s['parts']:   # each part as the envelope it needs: a box standing on its side of the board
        z = t if side != 'bottom' else -height * mm
        envelope = BRepPrimAPI_MakeBox(gp_Pnt((x - sx / 2) * mm, (y - sy / 2) * mm, z), sx * mm, sy * mm, height * mm).Shape()
        board = tuned_boolean(BRepAlgoAPI_Fuse, board, envelope).Shape()
    return _single_solid(board, 'Circuit board')


KERNEL_OPS = {
    'assignPlasticRule': ({'solid': 'Solid', 'rule': 'String'}, {'solid': 'Solid'}, _routing('solid', 'rule'), op_assign_plastic_rule,
                          'Names the plastic rule (wall band, draft, sink and rib ratios) a part is judged by in the mould check'),
    'faceAppearance': ({'solid': 'Solid', 'at': 'List<Point>', 'colour': 'String'}, {'solid': 'Solid'}, _routing('solid', 'at', 'colour'), op_face_appearance,
                       'A colour or a finish on the faces nearest the points, or those a selector names; STEP (XCAF) and 3MF carry it per face'),
    'stockSize': ({'solid': 'Solid', 'kind': 'String', 'margin': 'Length'}, {'solid': 'Solid'}, _routing('solid', 'kind', 'margin'), op_stock_size,
                  'The stock a part is cut from (its oriented bounding box) as Stock size and Stock thickness properties, for the cost estimate and nesting'),
    'revolvedRib': ({'solid': 'Solid', 'axis': 'Line', 'points': 'List<Point>', 'thickness': 'Length'}, {'solid': 'Solid'}, _routing('solid', 'axis', 'points', 'thickness'),
                    op_revolved_rib, 'Open CASCADE BRepFeat_MakeRevolutionForm: a rib on a round part from its edge in a plane through the axis'),
    'glueParts': ({'target': 'Solid', 'tools': 'List<Solid>', 'glue': 'String'}, {'solid': 'Solid'}, _routing('target', 'tools', 'glue'), op_glue_parts,
                  'Open CASCADE fuse with the glue option (BOPAlgo_GlueShift or GlueFull) for parts whose faces touch'),
    'partingSurface': ({'solid': 'Solid', 'curve': 'Curve', 'plane': 'Plane', 'angle': 'Angle', 'length': 'Length', 'mode': 'String', 'across': 'Boolean'}, {'surface': 'Surface'},
                       _routing('solid', 'curve', 'plane', 'angle', 'length', 'mode', 'across'), op_parting_surface,
                       'Mould parting surfaces from the parting line: the run-off surface outward on the parting plane, or a drafted shut-off wall along the pull (BRepOffsetAPI_MakeDraft)'),
    'coreCavity': ({'solid': 'Solid', 'plane': 'Plane', 'margin': 'Length'}, {'core': 'Solid', 'cavity': 'Solid'}, _routing('solid', 'plane', 'margin'), op_core_cavity,
                   'Open CASCADE BOPAlgo_CellsBuilder: a mould block around the part split at the parting plane into core and cavity'),
    'pcbFromGerber': ({'path': 'String', 'drills': 'String', 'placement': 'String', 'thickness': 'Length'}, {'solid': 'Solid'}, _routing('path', 'drills', 'placement', 'thickness'),
                      op_pcb, 'A circuit board from its Gerber outline, Excellon drills and placement file, for designing its enclosure'),
}
BUILDERS = {'p6_frame_box': _make_frame_box, 'p6_revolved_rib': _make_revolved_rib, 'p6_glue': _make_glue, 'p6_parting': _make_parting,
            'p6_mould_half': _make_mould_half, 'p6_boundary_fill': _make_boundary_fill, 'p6_pcb': _make_pcb}
