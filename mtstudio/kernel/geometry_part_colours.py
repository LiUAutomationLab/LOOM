"""Analyses that colour the part itself: draft against a pull direction, wall thickness, accessibility from tool directions, one colour per
component. Each returns an analysis mesh (geometry_surface_quality.analysis_mesh) with one value per node, a legend that says how values
become colours, and numbers worth reading without the picture (the smallest wall, the reachable area).

Legends (drawn by ui/src/analysisOverlays.js):
  {'type': 'range', 'min', 'max', 'unit', 'label'}                       a colour ramp from min to max
  {'type': 'bands', 'bands': [{'upto', 'color', 'label'}, ...]}          the first band whose `upto` is >= the value; the last has upto None (no limit)
  {'type': 'classes', 'classes': [{'label', 'color'}, ...]}               the value is the index of its class
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_surface_quality import analysis_mesh, faces, size_of

DRAFT_COLOURS = {'negative': '#3b6fd9', 'little': '#e8b030', 'straight': '#d9453b', 'positive': '#3aa05a'}
STRAIGHT_DEG = 0.01      # a face within this of the pull direction has no draft at all


def _unit(vector):
    length = math.sqrt(sum(c * c for c in vector))
    if length <= 1e-15:
        raise ValueError('A direction must not be zero')
    return [c / length for c in vector]


def _draft_deg(normal, pull):
    """The draft angle of a surface with outward `normal` against the pull: 0 for a wall parallel to the pull, +90 for a face that looks along it."""
    if normal is None:
        return 0.0
    return math.degrees(math.asin(max(-1.0, min(1.0, sum(n * p for n, p in zip(normal, pull))))))


def draft_legend(minimum):
    return {'type': 'bands', 'label': f'Draft against the pull (minimum {minimum:g}°)', 'unit': 'deg', 'bands': [
        {'upto': -minimum, 'color': DRAFT_COLOURS['negative'], 'label': f'Negative draft ≥ {minimum:g}° (other mould half)'},
        {'upto': -STRAIGHT_DEG, 'color': DRAFT_COLOURS['little'], 'label': f'Too little draft (under {minimum:g}°)'},
        {'upto': STRAIGHT_DEG, 'color': DRAFT_COLOURS['straight'], 'label': 'No draft (parallel to the pull)'},
        {'upto': minimum - 1e-9, 'color': DRAFT_COLOURS['little'], 'label': f'Too little draft (under {minimum:g}°)'},
        {'upto': None, 'color': DRAFT_COLOURS['positive'], 'label': f'Positive draft ≥ {minimum:g}°'}]}


def _draft_class(angle, minimum):
    if abs(angle) <= STRAIGHT_DEG:
        return 'straight'
    if abs(angle) < minimum - 1e-9:
        return 'little'
    return 'positive' if angle > 0 else 'negative'


def _face_area(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return abs(props.Mass())


def _face_samples(face, grid):
    """(u, v) points on a grid over the face's parameter box that lie on the face; the cell centres, so a face split exactly in half samples half."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt2d
    umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
    classifier, found = BRepClass_FaceClassifier(), []
    for i in range(grid):
        for j in range(grid):
            u, v = umin + (umax - umin) * (i + 0.5) / grid, vmin + (vmax - vmin) * (j + 0.5) / grid
            classifier.Perform(face, gp_Pnt2d(u, v), 1e-9)
            if classifier.State() in (TopAbs_IN, TopAbs_ON):
                found.append((u, v))
    return found


def _point_normal(face, u, v):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.TopAbs import TopAbs_REVERSED
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-9)
    point = props.Value()
    if not props.IsNormalDefined():
        return [point.X(), point.Y(), point.Z()], None
    n = props.Normal()
    normal = [n.X(), n.Y(), n.Z()]
    if face.Orientation() == TopAbs_REVERSED:
        normal = [-c for c in normal]
    return [point.X(), point.Y(), point.Z()], normal


# ---------------------------------------------------------------- draft
def draft_analysis(shape, pull=(0, 0, 1), minimum_deg=1.0, *, grid=6, deflection=None):
    """Draft at every node against `pull` (degrees), and one row per face: its smallest and largest draft, area and verdict
    (the worst class found on it). A cone opening along the pull reads its half angle; a box's walls read 0."""
    pull = _unit(pull)
    mesh = analysis_mesh(shape, lambda node: _draft_deg(node.normal, pull), deflection=deflection)
    rows, area_by_class = [], {key: 0.0 for key in DRAFT_COLOURS}
    order = ('straight', 'little', 'negative', 'positive')
    for index, face in enumerate(faces(shape)):
        angles = [_draft_deg(_point_normal(face, u, v)[1], pull) for u, v in _face_samples(face, grid)]
        if not angles:
            continue
        classes = {_draft_class(angle, minimum_deg) for angle in angles}
        verdict = min(classes, key=order.index)
        area = _face_area(face)
        area_by_class[verdict] += area
        rows.append({'face': index, 'min_deg': min(angles), 'max_deg': max(angles), 'area_m2': area, 'class': verdict})
    return {'mesh': mesh, 'pull': pull, 'minimum_deg': minimum_deg, 'faces': rows, 'area_by_class_m2': area_by_class, 'legend': draft_legend(minimum_deg)}


# ---------------------------------------------------------------- wall thickness
def _intersector(shape):
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    finder = IntCurvesFace_ShapeIntersector()
    finder.Load(shape, 1e-7)
    return finder


def _first_hit(finder, point, direction, start, reach):
    """The distance along the ray to the first surface beyond `start`, or None."""
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    finder.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*direction)), start, reach)
    hits = [finder.WParameter(i) for i in range(1, finder.NbPnt() + 1) if finder.WParameter(i) > start]
    return min(hits) if hits else None


WALL_RAYS = 1500      # about how many places on a body its walls are measured at


def thinnest_wall(shape, minimum=0.0):
    """{'min_wall_m', 'at_m', 'thin': places under `minimum`, 'places'}: the walls measured straight through at places inside each face, never on an
    edge, where the line runs along the next face or leaves at once and a solid shaft would read nanometres (found on the ToolBox, 2026-12-13)."""
    size, every = size_of(shape), faces(shape)
    finder, start = _intersector(shape), max(size * 1e-7, 1e-9)
    grid = min(max(round(math.sqrt(WALL_RAYS / max(len(every), 1))), 2), 8)
    least, at, thin, places = None, None, 0, 0
    for face in every:
        for u, v in _face_samples(face, grid):
            point, normal = _point_normal(face, u, v)
            depth = normal and _first_hit(finder, point, [-c for c in normal], start, size * 2)
            if not depth:
                continue
            places += 1
            thin += depth < minimum
            if least is None or depth < least:
                least, at = depth, point
    return {'min_wall_m': least, 'at_m': at, 'thin': thin, 'places': places}


def thickness_analysis(shape, minimum=None, *, deflection=None):
    """Wall thickness at every node: the distance from the node, straight into the material against the outward normal, to where the ray leaves
    the part. A plate 2 mm thick reads 2 mm on both its faces. With `minimum` (metres) the walls under it are counted and drawn red."""
    size = size_of(shape)
    finder, start = _intersector(shape), max(size * 1e-7, 1e-9)

    def value(node):
        return None if node.normal is None else _first_hit(finder, node.point, [-c for c in node.normal], start, size * 2)

    mesh = analysis_mesh(shape, value, deflection=deflection or max(size * 0.006, 1e-6), angular=0.4)
    found = [t for t in mesh['values'] if t is not None]
    walls = thinnest_wall(shape, minimum or 0.0)      # the smallest number comes from inside the faces; the nodes only colour the part
    report = {'mesh': mesh, 'min_thickness_m': walls['min_wall_m'], 'at_m': walls['at_m'],
              'max_thickness_m': max(found) if found else None}
    top = max(found) if found else 1.0
    if minimum:
        report['minimum_m'] = minimum
        report['under_minimum'] = walls['thin']
        report['legend'] = {'type': 'bands', 'label': 'Wall thickness', 'unit': 'm', 'bands': [
            {'upto': minimum, 'color': '#d9453b', 'label': f'Thinner than {minimum * 1000:g} mm'},
            {'upto': None, 'color': '#3aa05a', 'label': 'Thick enough'}]}
    else:
        report['legend'] = {'type': 'range', 'min': report['min_thickness_m'] or 0.0, 'max': top, 'unit': 'm', 'label': 'Wall thickness', 'reverse': True}
    return report


# ---------------------------------------------------------------- accessibility
ACCESS_COLOURS = ['#3aa05a', '#2f7fbf', '#8e5bc4', '#1aa3a3', '#c47a1a', '#7a9a1a']
BLOCKED, AWAY = '#d9453b', '#9aa0a6'


def accessibility(shape, directions=((0, 0, 1),), *, others=None, grid=8, deflection=None):
    """Can a tool coming from a direction reach each point of the surface? A point is reached from direction d when its face looks toward d
    (outward normal · d > 0) and a straight line from it toward d meets nothing: neither this part nor any of `others` (the rest of the model).
    Per node: the index of the first direction that reaches it, else 'blocked' (it looks toward a direction but something is in the way) or
    'faces away'. Areas are measured on a grid over each face (cell centres), not the display mesh."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    directions = [_unit(d) for d in directions]
    if not directions:
        raise ValueError('Give at least one tool direction')
    everything = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(everything)
    builder.Add(everything, shape)
    for other in others or ():
        builder.Add(everything, other)
    size = size_of(everything)
    finder, start = _intersector(everything), max(size * 1e-6, 1e-8)
    blocked_class, away_class = len(directions), len(directions) + 1

    def classify(point, normal):
        if normal is None:
            return away_class
        facing = False
        for index, direction in enumerate(directions):
            if sum(n * d for n, d in zip(normal, direction)) <= 1e-9:
                continue
            facing = True
            lifted = [p + n * start * 2 for p, n in zip(point, normal)]
            if _first_hit(finder, lifted, direction, start, size * 4) is None:
                return index
        return blocked_class if facing else away_class

    mesh = analysis_mesh(shape, lambda node: classify(node.point, node.normal), deflection=deflection or max(size * 0.004, 1e-6))
    areas = [0.0] * (len(directions) + 2)
    for face in faces(shape):
        samples = _face_samples(face, grid)
        if not samples:
            continue
        share = _face_area(face) / len(samples)
        for u, v in samples:
            areas[classify(*_point_normal(face, u, v))] += share
    labels = [f'Reached from ({", ".join(f"{c:g}" for c in d)})' for d in directions]
    classes = [{'label': label, 'color': ACCESS_COLOURS[i % len(ACCESS_COLOURS)]} for i, label in enumerate(labels)]
    classes += [{'label': 'Blocked: something is in the way', 'color': BLOCKED}, {'label': 'Faces away from every direction', 'color': AWAY}]
    return {'mesh': mesh, 'directions': directions, 'area_reached_m2': sum(areas[:len(directions)]), 'area_by_direction_m2': areas[:len(directions)],
            'area_blocked_m2': areas[blocked_class], 'area_away_m2': areas[away_class], 'legend': {'type': 'classes', 'classes': classes}}


# ---------------------------------------------------------------- one colour per component
def component_colour(index):
    """A distinct, readable colour for the index-th component (hues a golden angle apart)."""
    import colorsys
    hue = (index * 0.618033988749895) % 1.0
    r, g, b = colorsys.hls_to_rgb(hue, 0.52, 0.62)
    return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))


def component_colours(named):
    """named: [(label, shape)] -> one mesh per component, every node valued with its component's index, and a legend naming them."""
    bodies = []
    for index, (label, shape) in enumerate(named):
        mesh = analysis_mesh(shape, lambda node, i=index: i, angular=0.4)
        bodies.append({'label': label, 'mesh': mesh, 'color': component_colour(index)})
    return {'bodies': bodies, 'legend': {'type': 'classes', 'classes': [{'label': body['label'], 'color': body['color']} for body in bodies]}}
