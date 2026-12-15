"""Moulds for parts with openings (gap audit 2026-12-13, TR-142): the openings of the part are closed with patches (shut-offs), so the steel on one side of a
hole can go with the core and the steel on the other side with the cavity; and a side core takes out of a half the steel that stands in a hole of the side.

The steel is the mould block less the part, cut by the parting plane and by a patch in every closed edge loop inside a face. A piece of it that reaches the top
of the block is cavity, one that reaches the bottom is core, and one between them goes to the half it can leave the part with."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _dot, _mul, _sub, _unit
from mtstudio.kernel.geometry_plastic_halves import area_of, common, volume_of

NUDGE = 1e-5      # how far a piece is moved to see whether the part stands in its way


def _moved(shape, way, far):
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.kernel_options import moved_shape
    return moved_shape(shape, _translation(_mul(far, way)))


def held(piece, part, way):
    """The area (m2) of the part that stands in the way of a piece that leaves it along `way`: what the piece runs into when it is moved a hair."""
    return max(0.0, volume_of(common(_moved(piece, way, NUDGE), part))) / NUDGE


def _loop_face(wire, face):
    """A patch in a closed edge loop: flat where the loop is flat, on the round of the face where that is a cylinder, a smooth filling anywhere else."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    flat = BRepBuilderAPI_MakeFace(wire, True)
    if flat.IsDone():
        return flat.Face()
    round_ = _round_patch(wire, face)
    if round_ is not None:
        return round_
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeFilling
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge, occ_face
    fill, walk = BRepOffsetAPI_MakeFilling(), TopExp_Explorer(wire, TopAbs_EDGE)
    while walk.More():
        fill.Add(occ_edge(walk.Current()), GeomAbs_C0)
        walk.Next()
    fill.Build()
    if not fill.IsDone():
        raise ValueError('Mould with openings: one opening of the part could not be closed with a patch')
    return occ_face(fill.Shape())


def _round_patch(wire, face):
    """The piece of a cylinder inside a loop on it, with the seam of the cylinder turned to the far side; None when the face is no cylinder or it does not close."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.ShapeFix import ShapeFix_Face
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_construct import _xyz
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Cylinder:
        return None
    cylinder, points = surface.Cylinder(), _ring_points(wire)
    foot, way = _xyz(cylinder.Axis().Location()), _xyz(cylinder.Axis().Direction())
    middle = _sub([sum(p[k] for p in points) / len(points) for k in range(3)], foot)
    out = _sub(middle, _mul(_dot(middle, way), way))
    if math.hypot(*out) < 1e-9:
        return None
    made = BRepBuilderAPI_MakeFace(Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*foot), gp_Dir(*way), gp_Dir(*_mul(-1, out))), cylinder.Radius()), wire, True)
    if not made.IsDone():
        return None
    fix = ShapeFix_Face(made.Face())
    fix.Perform()
    fix.FixOrientation()
    patch, span = fix.Face(), max(math.dist(points[0], p) for p in points)
    return patch if BRepCheck_Analyzer(patch).IsValid() and area_of(patch) < 4 * span ** 2 else None


def hole_loops(face):
    """The closed edge loops inside a face. On a round face a hole may lie over the seam, where the face is sewn to itself: its edges are then part of the outer
    wire. The seam is left out there, the other edges are joined into rings, and a ring that does not go round the axis is a hole."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_construct import _xyz
    from mtstudio.kernel.geometry_kernel import _face_wires
    from mtstudio.kernel.occ_compat import occ_edge
    outer, holes = _face_wires(face)
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() not in (GeomAbs_Cylinder, GeomAbs_Cone):
        return holes
    edges, seam, walk = [], False, TopExp_Explorer(outer, TopAbs_EDGE)
    while walk.More():
        edge = occ_edge(walk.Current())
        if BRep_Tool.IsClosed_s(edge, face):
            seam = True
        elif not BRep_Tool.Degenerated_s(edge):
            curve = BRepAdaptor_Curve(edge)
            a, b = curve.FirstParameter(), curve.LastParameter()
            edges.append((edge, [_xyz(curve.Value(a + (b - a) * k / 12)) for k in range(13)]))
        walk.Next()
    if not seam:
        return holes
    axis = (surface.Cylinder() if surface.GetType() == GeomAbs_Cylinder else surface.Cone()).Axis()
    middle, way = _xyz(axis.Location()), _xyz(axis.Direction())
    from mtstudio.kernel.sketch import plane_basis
    u, v, _ = plane_basis(way)
    angle = lambda p: math.atan2(_dot(_sub(p, middle), v), _dot(_sub(p, middle), u))
    while edges:
        first, points = edges.pop()
        ring, maker = list(points), BRepBuilderAPI_MakeWire(first)
        while math.dist(ring[0], ring[-1]) > 1e-6:
            found = next((k for k, (_, run) in enumerate(edges) if min(math.dist(run[0], ring[-1]), math.dist(run[-1], ring[-1])) < 1e-6), None)
            if found is None:
                break
            edge, run = edges.pop(found)
            maker.Add(edge)
            ring += (run if math.dist(run[0], ring[-1]) < 1e-6 else run[::-1])[1:]
        turned = sum(math.remainder(angle(q) - angle(p), 2 * math.pi) for p, q in zip(ring, ring[1:]))
        if math.dist(ring[0], ring[-1]) < 1e-6 and abs(turned) < math.pi and maker.IsDone():
            holes.append(maker.Wire())
    return holes


def patches_of(part):
    """The patches: one in every closed loop inside a face of the part (a hole's edge), less those that lie in the part itself (the foot of a boss)."""
    from mtstudio.kernel.geometry_surface_quality import faces
    found = []
    for face in faces(part):
        for wire in hole_loops(face):
            patch = _loop_face(wire, face)
            if area_of(common(patch, part)) < 0.5 * area_of(patch):
                found.append(patch)
    return found


def _split(shape, tools):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from mtstudio.kernel.geometry_bodies import solids_of
    from mtstudio.kernel.occ_compat import list_of_shape
    maker, what, by = BRepAlgoAPI_Splitter(), list_of_shape(), list_of_shape()
    what.Append(shape)
    for tool in tools:
        by.Append(tool)
    maker.SetArguments(what)
    maker.SetTools(by)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('Mould with openings: the mould block could not be split')
    return solids_of(maker.Shape())


def _halves(s):
    """{'core': [pieces], 'cavity': [pieces], 'undercut': area in m2, 'patches': count}."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.geometry_face_edit import _big_plane_face
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.ops.make import _mould_block
    part, normal = build_shape(s['solid']), s['normal']
    block = _mould_block(part, normal, s['margin'])
    low, high = _span(block, normal)
    at = _dot(s['origin'], normal)
    if not low + 1e-7 < at < high - 1e-7:
        raise ValueError('Mould with openings: the parting plane is outside the mould block. Put it through the part or at its edge')
    from mtstudio.kernel.geometry_mould_rims import rim_patches
    patches = [*patches_of(part), *(patch for spot in s.get('openings') or [] for patch in rim_patches(part, spot))]
    pieces = _split(BRepAlgoAPI_Cut(block, part).Shape(), [_big_plane_face(s['origin'], normal, 4 * (high - low) + 4 * _size(block)), *patches])
    down, out, undercut = _mul(-1, normal), {'core': [], 'cavity': [], 'patches': len(patches)}, 0.0
    spans = [_span(piece, normal) for piece in pieces]
    top, bottom = [p for p, span in zip(pieces, spans) if span[1] > high - 1e-7], [p for p, span in zip(pieces, spans) if span[0] < low + 1e-7]
    for piece, span in zip(pieces, spans):
        up_stop, down_stop = held(piece, part, normal), held(piece, part, down)
        if span[1] > high - 1e-7:
            side = 'cavity'
        elif span[0] < low + 1e-7:
            side = 'core'
        elif up_stop < 1e-9 and down_stop < 1e-9:
            side = s['pins']      # the steel in a through hole: it can leave both ways
        elif up_stop > 1e-9 and down_stop > 1e-9 and max(up_stop, down_stop) < 4 * min(up_stop, down_stop):      # a side hole: it stays with the half outside it, for a side core to take out
            side = 'cavity' if any(_touch(piece, other) for other in top) or not any(_touch(piece, other) for other in bottom) else 'core'
        else:
            side = 'cavity' if up_stop <= down_stop else 'core'
        out[side].append(piece)
        undercut += up_stop if side == 'cavity' else down_stop
    out['undercut'] = undercut
    return out


def _touch(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    return BRepExtrema_DistShapeShape(a, b).Value() < 1e-7


def _size(shape):
    from mtstudio.kernel import geometry_construct as gc
    return gc._diagonal(shape)


def make_half(s):
    """Build op mould_shut_half: the core or the cavity, in one piece."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    pieces = _halves(s)[s['side']]
    if not pieces:
        raise ValueError(f"Mould with openings: the parting plane leaves no {s['side']}. Put it through the part or at its edge")
    shape = pieces[0]
    for piece in pieces[1:]:
        shape = _boolean_shape('union', shape, piece)
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    unify.Build()
    try:
        return _single_solid(unify.Shape(), s['side'].capitalize())
    except ValueError as error:
        raise ValueError(f"Mould with openings: the {s['side']} comes out in separate pieces. Choose the other half for the steel in the holes (pins), or move the parting plane. For an opening that runs over more than one face, click one of its edges under openings") from error


def op_shut_off_holes(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _num, native_solid, shape_of, spec_of
    origin, normal = gc.plane_of(raw['plane'], 'Parting plane')
    pins = str(raw.get('pins') or 'core').strip().lower()
    if pins not in ('core', 'cavity'):
        raise ValueError('pins must be core or cavity')
    spec = {'op': 'mould_shut_half', 'solid': spec_of(raw['solid']), 'origin': list(origin), 'normal': list(normal), 'margin': _num(raw['margin'], 'margin', positive=True), 'pins': pins,
            **({'openings': gc.picks(raw, 'openingEdges')[0]} if raw.get('openingEdges') else {})}
    found = _halves(spec)
    halves = {side: native_solid({**spec, 'side': side}) for side in ('core', 'cavity')}
    from mtstudio.kernel.ops.make import _mould_block
    part = shape_of(raw['solid'])
    block, body = volume_of(_mould_block(part, spec['normal'], spec['margin'])), volume_of(part)
    if abs(block - body - halves['core']['volume'] - halves['cavity']['volume']) > 1e-4 * body + 1e-6 * block:
        raise ValueError('Mould with openings: the two halves and the part do not fill the mould block. Check the part for faults, or move the parting plane')
    for side, half in halves.items():
        half['properties'] = {'Mould half': side.capitalize(), 'Shut-off patches': str(found['patches'])}
    if found['undercut'] > 1e-8:      # 0.01 mm2
        halves['cavity']['warnings'] = [f"The mould does not open: {found['undercut'] * 1e6:.2f} mm2 of the part holds it back along the pull direction. "
                                        'Take the steel in a side hole out with Side core, or change the part']
    return halves


# ---------------------------------------------------------------- side core
def make_side_core(s):
    """Build op mould_side_core: the slider (a column through the half, out to its side) or what stays of the half."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_bodies import solids_of
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    half = build_shape(s['half'])
    block = lambda corner, size: BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*s['way']), gp_Dir(*s['along'])), *size).Shape()
    box = block(s['corner'], s['size'])
    if s.get('neck'):      # as wide as the hole up to the outside of the part, and the full width from there
        start = _span(box, s['way'])[0]
        ahead = s['beyond'] - start
        box = _boolean_shape('union', block(s['neck']['corner'], s['neck']['size']), block(_add(s['corner'], _mul(ahead, s['way'])), [*s['size'][:2], s['size'][2] - ahead]))
    pieces = [piece for piece in solids_of(common(half, box)) if _span(piece, s['way'])[1] > s['beyond'] + 1e-6]      # the steel that reaches outside the part
    if not pieces:
        raise ValueError('Side core: this half of the mould has no steel outside the hole. Choose the other half')
    slider = pieces[0]
    for piece in pieces[1:]:
        slider = _boolean_shape('union', slider, piece)
    slider = _single_solid(slider, 'Side core')
    return slider if s['part'] == 'slider' else _single_solid(_boolean_shape('difference', half, slider), 'Mould half')


def _ring_points(wire):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_construct import _xyz
    from mtstudio.kernel.occ_compat import occ_edge
    points, walk = [], TopExp_Explorer(wire, TopAbs_EDGE)
    while walk.More():
        curve = BRepAdaptor_Curve(occ_edge(walk.Current()))
        a, b = curve.FirstParameter(), curve.LastParameter()
        points += [_xyz(curve.Value(a + (b - a) * k / 24)) for k in range(25)]
        walk.Next()
    return points


def _hole_at(part, near):
    """(the points round the hole nearest a click, the way out of the part there)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.kernel import geometry_construct as gc
    face = gc.picked_face(part, near)
    holes = hole_loops(face)
    if not holes:
        raise ValueError('Side core: that face has no hole in it. Click the outside face that the side hole goes into, close to the hole')
    spot = BRepBuilderAPI_MakeVertex(gp_Pnt(*near)).Vertex()
    wire = min(holes, key=lambda w: BRepExtrema_DistShapeShape(spot, w).Value())
    points = _ring_points(wire)
    return points, gc.surface_point(face, [sum(p[k] for p in points) / len(points) for k in range(3)])[1]      # square to the face in the middle of the hole


def op_side_core(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, shape_of, spec_of
    from mtstudio.kernel.sketch import plane_basis
    part, half, margin = shape_of(raw['part']), shape_of(raw['half']), _num(raw['margin'], 'margin', nonnegative=True)
    points, way = _hole_at(part, gc.picks(raw, 'at', 1)[0][0])
    if isinstance(raw.get('axis'), dict):      # a hole that does not go square into its face
        start, end = gc.line_of(raw['axis'])
        along = _unit(_sub(end, start))
        way = along if _dot(along, way) > 0 else _mul(-1, along)
    u, v, way = (list(c) for c in plane_basis(list(way)))
    reach = [(min(_dot(p, axis) for p in points), max(_dot(p, axis) for p in points)) for axis in (u, v)]
    body, steel = _span(part, way), _span(half, way)
    low = body[0] - 1e-3
    corner = _add(_add(_mul(reach[0][0] - margin, u), _mul(reach[1][0] - margin, v)), _mul(low, way))
    spec = {'op': 'mould_side_core', 'half': spec_of(raw['half']), 'corner': corner, 'way': way, 'along': u, 'beyond': body[1],
            'size': [reach[0][1] - reach[0][0] + 2 * margin, reach[1][1] - reach[1][0] + 2 * margin, steel[1] - low + 1e-3]}
    far, travel, stopped = max(_dot(p, way) for p in points), 0.0, True
    neck = {'corner': _add(_add(_mul(reach[0][0] - 1e-4, u), _mul(reach[1][0] - 1e-4, v)), _mul(low, way)), 'size': [reach[0][1] - reach[0][0] + 2e-4, reach[1][1] - reach[1][0] + 2e-4, spec['size'][2]]}
    for more in ({}, {'neck': neck}):      # the full width all the way; when the part stops that, only outside the part
        spec = {**spec, **more}
        shape = shape_of(native_solid({**spec, 'part': 'slider'}))
        travel = far - _span(shape, way)[0]      # far enough for its tip to clear the hole
        stopped = held(shape, part, way) > 1e-8 or any(volume_of(common(_moved(shape, way, travel * k / 8), part)) > 1e-12 for k in range(1, 9))
        if not stopped:
            break
    slider = native_solid({**spec, 'part': 'slider', 'travel': travel})      # Angle pin reads it
    if stopped:
        raise ValueError('Side core: the part stands in the way when the side core slides out. Give the direction of the hole as an axis, or use less steel round the hole (margin)')
    slider['properties'] = {'Mould half': 'Side core', 'Least travel': f'{travel * 1000:.1f} mm'}
    rest = _carry(native_solid({**spec, 'part': 'half'}), raw['half'])
    rest['properties'] = dict(rest.get('properties') or {})
    return {'half': rest, 'slider': slider}
