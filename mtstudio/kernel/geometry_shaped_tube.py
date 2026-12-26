"""Shaped tube: a tube or bar along any path whose cross-section is named (round, oval, aero, rounded rectangle, rectangle) and sized by width
and height, which can change along the path from the start section to an end section of another size or shape: a tapered post, an oval
tube flattening into a round one, an aero (teardrop) blade, a hydroformed tube. A wall makes it hollow with the outline offset inward.
As CATIA's variable-section sweep and Fusion's pipe do, for any part. "What the app needs for realistic models" (APP_GAPS note), 10.

Every section is one closed periodic B-spline through the same number of points at the same angles round its shape, so any two sections are
compatible for the pipe shell (BRepOffsetAPI_MakePipeShell) and the skin does not twist from one to the other. The width runs along the
section's first axis and the height along its second: the first axis is square to the path and to `up` (Z, or X where the path runs along Z),
turned about the path by `rotation`.
"""
from __future__ import annotations

import math

import numpy as np

SECTIONS = ('round', 'oval', 'aero', 'rounded rectangle', 'rectangle')
STATIONS = 64


def section_points(shape, width, height, corner=0.0, stations=STATIONS):
    """(stations, 2) points round the section in its own plane (u across, v up), anticlockwise from +u."""
    if shape not in SECTIONS:
        raise ValueError(f"section must be one of: {', '.join(SECTIONS)}")
    a, b = width / 2.0, height / 2.0
    theta = np.linspace(0.0, 2 * math.pi, stations, endpoint=False)
    c, s = np.cos(theta), np.sin(theta)
    if shape in ('round', 'oval'):
        if shape == 'round':
            b = a
        return np.column_stack([a * c, b * s])
    if shape == 'aero':
        # a teardrop: round nose toward -u, thinning to a fine tail toward +u, thickest a third of the way back
        return np.column_stack([a * c, b * s * (1 - 0.45 * c) / 1.0])
    # rectangles: the point where a ray at theta leaves the (rounded) rectangle; sharp corners are given a tiny radius so the spline holds them
    r = min(max(corner, 0.0 if shape == 'rounded rectangle' else min(a, b) * 0.02), min(a, b) * 0.999)
    if shape == 'rounded rectangle' and corner <= 0:
        r = min(a, b) * 0.3
    points = []
    for ci, si in zip(c, s):
        t = min(a / abs(ci) if abs(ci) > 1e-12 else math.inf, b / abs(si) if abs(si) > 1e-12 else math.inf)
        x, y = ci * t, si * t
        if abs(x) > a - r and abs(y) > b - r:      # in a corner: on the corner arc, along the same ray from the corner centre's side
            cx, cy = math.copysign(a - r, x), math.copysign(b - r, y)
            # the ray from the origin meets the corner circle: solve |p t - c| = r
            dx, dy = ci, si
            bq = -2 * (dx * cx + dy * cy)
            cq = cx * cx + cy * cy - r * r
            disc = max(bq * bq - 4 * cq, 0.0)
            t = (-bq + math.sqrt(disc)) / 2
            x, y = dx * t, dy * t
        points.append((x, y))
    return np.asarray(points)


def _frame(point, tangent, up, rotation):
    t = np.asarray(tangent, float)
    t /= np.linalg.norm(t)
    ref = np.asarray(up, float)
    if abs(np.dot(ref, t)) > 0.95:
        ref = np.array([1.0, 0, 0]) if abs(t[0]) < 0.9 else np.array([0, 1.0, 0])
    v = ref - t * np.dot(ref, t)
    v /= np.linalg.norm(v)
    u = np.cross(v, t)
    c, s = math.cos(rotation), math.sin(rotation)
    return np.asarray(point, float), u * c + v * s, -u * s + v * c, t


def _section_wire(points2d, origin, u, v):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    array = harray1_pnt(1, len(points2d))
    for k, (x, y) in enumerate(points2d, start=1):
        p = origin + u * x + v * y
        array.SetValue(k, gp_Pnt(*p))
    interpolate = GeomAPI_Interpolate(array, True, 1e-9)     # periodic: one smooth closed curve
    interpolate.Perform()
    if not interpolate.IsDone():
        raise ValueError('Shaped tube: the section could not be drawn (width and height must be above 0)')
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(interpolate.Curve()).Edge()).Wire()


def _level(spine, up, most=0.95):
    """Whether the path is never nearly along `up`, so the section can be kept square to it all the way."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.gp import gp_Pnt, gp_Vec
    curve = BRepAdaptor_CompCurve(spine)
    first, last = curve.FirstParameter(), curve.LastParameter()
    up = np.asarray(up, float) / np.linalg.norm(up)
    for k in range(65):
        p, d = gp_Pnt(), gp_Vec()
        curve.D1(first + (last - first) * k / 64, p, d)
        if d.Magnitude() > 1e-12 and abs(np.dot(up, d.Coord())) / d.Magnitude() > most:
            return False
    return True


def _pipe(spine, wires, orientation, up=(0, 0, 1)):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.gp import gp_Dir
    from mtstudio.kernel.geometry_kernel import _sound_solid
    # Square to `up` all the way, as both end sections are drawn. The frame that turns with the bend (Frenet) rolls half way round where an S-shaped
    # path changes its bend, and the skin between the two ends was squeezed there by 5 to 9 % of the volume (2026-12-17).
    level = orientation != 'fixed' and _level(spine, up)
    for held, transition in [(way, corner) for way in ((True, False) if level else (False,)) for corner in (BRepBuilderAPI_RoundCorner, BRepBuilderAPI_RightCorner)]:
        pipe = BRepOffsetAPI_MakePipeShell(spine)
        pipe.SetTransitionMode(transition)
        if held:
            pipe.SetMode(gp_Dir(*up))
        else:
            pipe.SetMode(orientation != 'fixed')
        for wire in wires:
            pipe.Add(wire, False, False)
        try:
            pipe.Build()
        except Exception:
            continue
        if pipe.IsDone() and pipe.MakeSolid() and _sound_solid(pipe.Shape()):
            return pipe.Shape()
    raise ValueError('Shaped tube: the sweep failed; the section may be too large for a tight bend of the path')


def make_shaped_tube(s):
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.kernel_options import tune
    spine = curve_wire(s['path'])
    reach = BRepAdaptor_CompCurve(spine)
    ends = []
    for parameter in (reach.FirstParameter(), reach.LastParameter()):
        point, tangent = gp_Pnt(), gp_Vec()
        reach.D1(parameter, point, tangent)
        ends.append(((point.X(), point.Y(), point.Z()), (tangent.X(), tangent.Y(), tangent.Z())))
    frames = [_frame(p, t, s['up'], s['rotation']) for p, t in ends]
    outer = [section_points(s['section'], s['width'], s['height'], s['corner']),
             section_points(s['endSection'], s['endWidth'], s['endHeight'], s['corner'])]
    solid = _pipe(spine, [_section_wire(pts, o, u, v) for pts, (o, u, v, _) in zip(outer, frames)], s['orientation'], s['up'])
    if s['wall'] > 0:
        inner = []
        for (shape, w, h), (o, u, v, _) in zip(((s['section'], s['width'], s['height']), (s['endSection'], s['endWidth'], s['endHeight'])), frames):
            if s['wall'] * 2 >= min(w, h):
                raise ValueError('Shaped tube: the wall must be less than half the smaller of width and height')
            inner.append(_section_wire(_bore(shape, w, h, s['corner'], s['wall']), o, u, v))
        cut = tune(BRepAlgoAPI_Cut(solid, _pipe(spine, inner, s['orientation'], s['up'])))
        cut.Build()
        if not cut.IsDone() or cut.Shape().IsNull():
            raise ValueError('Shaped tube: the bore could not be cut (the wall may be too thick for the section)')
        solid = cut.Shape()
    return _single_solid(solid, 'Shaped tube')


def _bore(shape, width, height, corner, wall):
    """The bore outline: the section offset inward by the wall; where that folds over itself (the fine tail of an aero section, a corner
    tighter than the wall) the same shape made 2 x wall smaller instead, so the bore is always one clean outline."""
    outline = section_points(shape, width, height, corner)
    bore = _offset_inward(outline, wall)
    before, after = np.roll(outline, -1, axis=0) - outline, np.roll(bore, -1, axis=0) - bore
    if np.all(np.einsum('ij,ij->i', before, after) > 0):
        return bore
    return section_points(shape, width - 2 * wall, height - 2 * wall, max(corner - wall, 0.0))


def _offset_inward(points, wall):
    """The closed outline moved inward by `wall` along its normals (the same number of points, so the bore's sections match too)."""
    n = len(points)
    nxt, prv = np.roll(points, -1, axis=0), np.roll(points, 1, axis=0)
    tangent = nxt - prv
    normal = np.column_stack([tangent[:, 1], -tangent[:, 0]])          # outward for an anticlockwise outline
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    return points - normal * wall


def op_shaped_tube(raw):
    from mtstudio.kernel.geometry_features import path_spec
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    section = str(raw.get('section') or 'round').strip().lower()
    end_section = str(raw.get('endSection') or '').strip().lower() or section
    for name in (section, end_section):
        if name not in SECTIONS:
            raise ValueError(f"section must be one of: {', '.join(SECTIONS)}")
    path = raw.get('path')
    if not isinstance(path, dict) and isinstance(raw.get('line'), dict):     # a straight tube along a Line
        from mtstudio.kernel.geometry_kernel import _line
        start, end = _line(raw['line'], 'line')
        path = {'kind': 'polyline', 'points': [{'coordinates': list(start)}, {'coordinates': list(end)}]}
    if not isinstance(path, dict):
        raise ValueError('Shaped tube needs a path (a curve) or a line')
    width = _num(raw['width'], 'width', positive=True)
    height = _num(raw.get('height') or width, 'height', positive=True)
    end_width = _num(raw.get('endWidth') or width, 'endWidth', positive=True)
    end_height = _num(raw.get('endHeight') or (height if not raw.get('endWidth') else end_width * height / width), 'endHeight', positive=True)
    wall = _num(raw.get('wall') or 0.0, 'wall', nonnegative=True)
    orientation = str(raw.get('orientation') or 'follow').strip().lower()
    if orientation not in ('follow', 'fixed'):
        raise ValueError('orientation must be "follow" or "fixed"')
    spec = {'op': 'p27_shaped_tube', 'path': path_spec(path), 'section': section, 'endSection': end_section, 'width': width,
            'height': height, 'endWidth': end_width, 'endHeight': end_height, 'wall': wall, 'corner': _num(raw.get('corner') or 0.0, 'corner', nonnegative=True),
            'rotation': _num(raw.get('rotation') or 0.0, 'rotation'), 'orientation': orientation,
            'up': [_num(raw.get(k, d), k) for k, d in (('upX', 0.0), ('upY', 0.0), ('upZ', 1.0))]}
    return native_solid(spec)
