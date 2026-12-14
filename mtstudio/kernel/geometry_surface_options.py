"""Surface options added in work package P12 (SolidCraft's options the Surface tools lacked): an extruded surface of any curve, a
loft through any number of section curves of any shape, and a ruled surface standing off the edges of a body. All keep a recipe (geometry_surface_recipes), so Thicken, Trim and Stitch
rebuild them exactly."""
from __future__ import annotations

from mtstudio.kernel.geometry_surface_recipes import curve_recipe, curve_wire, faces, kind, make, sewn


def _single(shape_, what):
    found = faces(shape_)
    if not found:
        raise ValueError(f'The {what} came out without a face')
    return shape_ if len(found) > 1 else found[0]


# ---------------------------------------------------------------- prism: any curve swept along a direction
@kind('prism')
def _prism(r):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Trsf, gp_Vec
    d, start, length = r['direction'], r.get('start', 0.0), r['length']
    wire = curve_wire(r['curve'])
    if start:
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*[c * start for c in d]))
        wire = BRepBuilderAPI_Transform(wire, move, True).Shape()
    prism = BRepPrimAPI_MakePrism(wire, gp_Vec(*[c * length for c in d]))
    prism.Build()
    if not prism.IsDone():
        raise ValueError('The curve could not be extruded in that direction: it may lie along it')
    found = faces(prism.Shape())
    return found[0] if len(found) == 1 else sewn(found)


# ---------------------------------------------------------------- section loft: any curves, any number
@kind('thru')
def _thru(r):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    sections = list(r['sections'])
    if r.get('closed'):
        sections.append(sections[0])
    maker = BRepOffsetAPI_ThruSections(False, bool(r.get('ruled')), 1e-6)
    maker.CheckCompatibility(True)
    for section in sections:
        maker.AddWire(curve_wire(section))
    maker.Build()
    if not maker.IsDone():
        raise ValueError('Open CASCADE could not loft through those sections: they may cross, or be open and closed mixed')
    return _single(maker.Shape(), 'lofted surface')


def op_section_loft_surface(raw):
    sections = [s for s in (raw.get('sections') or []) if s]
    if len(sections) < 2:
        raise ValueError('A loft needs at least two section curves')
    if len(sections) > 64:
        raise ValueError('A loft takes at most 64 sections')
    recipes = [curve_recipe(s, f'section {i + 1}') for i, s in enumerate(sections)]
    if len({bool(s.get('closed')) for s in recipes}) > 1:
        raise ValueError('The sections must all be open or all be closed')
    recipe = {'kind': 'thru', 'sections': recipes, 'ruled': bool(raw.get('ruled')), 'closed': bool(raw.get('closed'))}
    return {'surface': make(recipe, 'lofted surface')}


# ---------------------------------------------------------------- ruled surface off body edges
RULED_MODES = ('normal', 'tangent', 'angle', 'direction')
EDGE_SAMPLES = 24


def _edge_faces(shape_, edge):
    from mtstudio.kernel.geometry_sheet import _faces_of_edge
    out = []
    for face in _faces_of_edge(shape_, edge):
        if not any(face.IsSame(f) for f in out):
            out.append(face)
    return out


def _ruled_off(shape_, edge, raw, distance, mode, angle, vector, flip):
    """The ruled surface recipe between an edge and the same edge moved `distance` along the mode's direction at each of its points."""
    import math
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.geometry_surface_recipes import nearest
    curve = BRepAdaptor_Curve(edge)
    straight = curve.GetType() == GeomAbs_Line
    count = 2 if straight else EDGE_SAMPLES + 1
    first, last = curve.FirstParameter(), curve.LastParameter()
    neighbours = _edge_faces(shape_, edge)
    if mode != 'direction' and not neighbours:
        raise ValueError('The edge bounds no face to measure the normal from')
    face = None
    if neighbours:
        face = nearest(neighbours, list(_point(raw['face'], 'face'))) if isinstance(raw.get('face'), dict) else neighbours[0]
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    middle = None
    if face is not None:
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        c = props.CentreOfMass()
        middle = [c.X(), c.Y(), c.Z()]
    near_points, far_points = [], []
    for i in range(count):
        t = first + (last - first) * i / (count - 1)
        p, d = gp_Pnt(), gp_Vec()
        curve.D1(t, p, d)
        here = [p.X(), p.Y(), p.Z()]
        if mode == 'direction':
            way = vector
        else:
            _, n = surface_point(face, here)
            size = d.Magnitude() or 1.0
            tangent = [d.X() / size, d.Y() / size, d.Z() / size]
            across = [tangent[1] * n[2] - tangent[2] * n[1], tangent[2] * n[0] - tangent[0] * n[2], tangent[0] * n[1] - tangent[1] * n[0]]
            if sum((h - m) * a for h, m, a in zip(here, middle, across)) < 0:      # away from the face, past its edge
                across = [-a for a in across]
            if mode == 'normal':
                way = n
            elif mode == 'tangent':
                way = across
            else:
                way = [math.cos(angle) * a + math.sin(angle) * b for a, b in zip(across, n)]
        if flip:
            way = [-c for c in way]
        near_points.append(here)
        far_points.append([h + distance * w for h, w in zip(here, way)])
    kind = 'polyline' if straight else 'spline'
    return {'kind': 'ruled', 'curveA': {'points': near_points, 'mode': kind, 'closed': False}, 'curveB': {'points': far_points, 'mode': kind, 'closed': False}}


def op_ruled_from_edges(raw):
    """A ruled surface standing off each picked edge of a solid, `distance` out: square to the face beside it (normal), on out along that face
    (tangent), at an angle between the two (angle, from the tangent toward the normal), or along a fixed direction. Several edges are sewn
    into one surface."""
    import math
    from mtstudio.kernel.geometry_construct import picked_edges, shape_of_input
    from mtstudio.kernel.geometry_kernel import _num
    mode = str(raw.get('mode') or 'normal').strip().lower()
    if mode not in RULED_MODES:
        raise ValueError(f"mode must be one of: {', '.join(RULED_MODES)}")
    distance = _num(raw['distance'], 'distance', positive=True)
    angle = _num(raw.get('angle') or 0.0, 'angle')
    vector = None
    if mode == 'direction':
        vector = [float(raw.get(k) or 0.0) for k in ('dx', 'dy', 'dz')]
        size = math.sqrt(sum(c * c for c in vector))
        if size < 1e-12:
            raise ValueError('Give a direction (dx, dy, dz) for mode direction')
        vector = [c / size for c in vector]
    shape_ = shape_of_input(raw.get('solid'))
    edges, _ = picked_edges(raw, None)
    if not edges:
        raise ValueError('Pick at least one edge (at)')
    corner = str(raw.get('corner') or 'none').strip().lower()
    from mtstudio.kernel.geometry_surface_options_more import RULED_CORNERS, corner_fills
    if corner not in RULED_CORNERS:
        raise ValueError(f"corner must be one of: {', '.join(RULED_CORNERS)}")
    recipes = [_ruled_off(shape_, edge, raw, distance, mode, angle, vector, bool(raw.get('flip'))) for edge in edges]
    if corner != 'none' and len(recipes) > 1:      # P15: the gaps at convex corners closed, mitred or rounded
        recipes += corner_fills(recipes, distance, corner)
    recipe = recipes[0] if len(recipes) == 1 else {'kind': 'sew', 'surfaces': recipes, 'tolerance': 1e-6}
    return {'surface': make(recipe, 'ruled surface off edges')}
