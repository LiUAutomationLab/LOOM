"""Work package P13: SolidCraft's Assemble options on MT's joints, couplings and exploded views (tools/feature_gaps/options_gaps.py).

Every option here is an input added to an existing operation (ops/assemble_options.py EXTENDS) whose default gives today's result, so a
saved model builds unchanged:

Frame joints (rigid, revolute, slider, cylindrical, ball, planar, pin-slot):
- fromEntity / toEntity   point (default: the point and the typed axis), face or edge: the origin is snapped onto what was picked near the
                          point. A flat face gives the point on it and its outward normal; a round face (cylinder, cone) or a circular edge
                          its axis (a circle's centre); a straight edge the point on it and its direction. The part side is picked on `solid`,
                          the parent side on `parent` (a face picked without a parent uses the direction the pick carries).
- relation                coincident (default), parallel (axes made parallel, the part is only turned), perpendicular (the part's axis
                          turned square to the parent's), pointOnPlane (the part's origin brought onto the parent's plane only: it keeps its
                          place in that plane), pointOnLine (onto the parent's axis line only: it keeps its place along the line), lineOnPlane (the part's axis
                          laid in the parent's plane: turned square to its normal and brought onto it)
- flip                    turns the parent's axis round (two faces put against each other instead of flush)
- toFrame                 world (default: toPoint and the to axis are where the parent is now, in the assembly) or parent (audit AS-020: they are
                          in the parent's own coordinates, as fromPoint is in the part's, and ride on the moves the parent was given: the joint is
                          a branch of a tree, so a part fixed to a hinged lid follows the lid when the hinge turns, as Motion's weld does)
- axisEnds                flip (default: as above) or picks: when both picks are round (a round face, a hole, a circular rim) the clicks
                          choose the way round, not flip: the part's end nearest its click leads into the parent's opening nearest its click

Joint origins: snap (point | face | edge, as above, on the solid), and an X direction (xx, xy, xz) kept with the origin; a joint between two
origins that both have one also lines up their X directions. OriginJoint also takes ball, planar and pinSlot joints and the relations.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_mechanism import _add, _cross, _dot, _mul, _norm, _perpendicular, _sub, _unit, entity

SNAPS = ('point', 'face', 'edge')
TO_FRAMES = ('world', 'parent')
FROM_FRAMES = ('world', 'part')
RELATIONS = ('coincident', 'parallel', 'perpendicular', 'pointOnPlane', 'pointOnLine', 'lineOnPlane')


def _word(raw, key, allowed, default):
    value = str(raw.get(key) or default).strip()
    lowered = {item.lower(): item for item in allowed}
    if value.lower() not in lowered:
        raise ValueError(f"{key} must be one of: {', '.join(allowed)}")
    return lowered[value.lower()]


def snapped(solid, value, kind, axis, what):
    """(origin, axis) of a frame picked as `kind` near the point `value` on `solid`; `axis` is the typed axis a point keeps."""
    return snapped_pick(solid, value, kind, axis, what)[:2]


def snapped_pick(solid, value, kind, axis, what):
    """snapped(), and what the pick was found on (geometry_mechanism.entity's record; None for a point or a face named without a solid)."""
    from mtstudio.kernel.geometry_kernel import _point
    point = list(_point(value, what))
    named = value.get('face') if isinstance(value, dict) else None
    if str(named or '').startswith('@') and solid is not None:      # a joint origin of the part, clicked: its point and its axis
        found = entity(solid, point, 'face', name=named)
        return list(found['p']), list(found['d']), found
    if kind == 'point':
        return point, axis, None
    carried = value.get('direction') if isinstance(value, dict) else None
    if solid is None:
        if kind == 'face' and carried:
            return point, _unit(list(carried)), None
        raise ValueError(f'{what} names a {kind}, so the joint needs the solid it lies on (parent) to find it')
    found = entity(solid, point, 'edge' if kind == 'edge' else 'face', facing=carried if kind == 'face' and carried else None,
                   name=value.get('face') if isinstance(value, dict) else None)      # the face's name written in the pick (AS-010)
    if found['kind'] == 'plane':
        return list(found['p']), _unit(found['d']), found
    if found['kind'] == 'point':          # a sphere: its centre, the typed axis
        return list(found['p']), axis, found
    base, along = list(found['p']), _unit(found['d'])
    if found['surface'] == 'circular edge':
        return base, along, found
    return _add(base, _mul(along, _dot(_sub(point, base), along))), along, found   # on the axis or the edge, level with the pick


# ---------------------------------------------------------------- axis ends from the picks (axisEnds "picks")
# A round face, a hole or a circular rim names an axis but not which way along it the part should go: flip only turns the part end for end. With
# axisEnds "picks" the clicks decide when both picks are round: the end of the part's round face (or of the round faces at a clicked rim) nearest
# its click is the end that leads, and the opening of the parent's hole (or shaft) nearest its click is where the part enters. Flat faces keep flip.
AXIS_ENDS = ('flip', 'picks')
ROUND = ('cylinder', 'cone', 'circular edge')


def is_round(found):
    return bool(found) and found.get('kind') == 'axis' and found.get('surface') in ROUND


def _samples(edge, count=17):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    points = []
    for index in range(count):
        at = curve.Value(first + (last - first) * index / (count - 1))
        points.append([at.X(), at.Y(), at.Z()])
    return points


def _edges_of(shape):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        found.append(occ_edge(explorer.Current()))
        explorer.Next()
    return found


def _coaxial(face, base, along):
    """Whether `face` is a cylinder or cone on the axis line (base, along)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() not in (GeomAbs_Cylinder, GeomAbs_Cone):
        return False
    axis = (surface.Cylinder() if surface.GetType() == GeomAbs_Cylinder else surface.Cone()).Axis()
    loc, d = axis.Location(), axis.Direction()
    d = [d.X(), d.Y(), d.Z()]
    if abs(abs(_dot(_unit(d), along)) - 1.0) > 1e-6:
        return False
    off = _sub([loc.X(), loc.Y(), loc.Z()], base)
    return _norm(_sub(off, _mul(along, _dot(off, along)))) < 1e-6


def axial_reach(solid, point, kind, found):
    """(low, high, at): how far the picked round face runs along its axis, measured from found['p'] along found['d'], and where the click is. A rim
    (circular edge) gives the reach of the round faces on its axis that meet it (a hole's wall, a pin's side), else of the whole solid."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.geometry_kernel import _unique_edges, _unique_faces, shape_of
    from mtstudio.kernel.geometry_mechanism import _nearest
    from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map
    shape = shape_of(solid)
    base, along = list(found['p']), _unit(found['d'])
    if kind == 'edge':
        edge, _ = _nearest(shape, _unique_edges(shape), point)
        ancestors = shape_ancestor_map()
        TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
        faces = [occ_face(face) for face in ancestors.FindFromKey(edge)] if ancestors.Contains(edge) else []
        faces = [face for face in faces if _coaxial(face, base, along)]
        pieces = faces or [shape]
    else:
        face, _ = _nearest(shape, _unique_faces(shape), point)
        pieces = [face]
    along_axis = [_dot(_sub(p, base), along) for piece in pieces for edge in _edges_of(piece) for p in _samples(edge)]
    return min(along_axis), max(along_axis), _dot(_sub(point, base), along)


def _nearer_end(reach):
    """+1 when the click is nearer the end at `high` (along the axis), -1 when nearer `low` (a tie: +1)."""
    low, high, at = reach
    return 1.0 if high - at <= at - low else -1.0


def picked_axes(part, from_point, from_kind, from_found, parent, to_point, to_kind, to_found):
    """(lead, into): the part's axis pointing out of its clicked end (the end that goes in) and the parent's axis pointing from its clicked
    opening into the hole (the way the part travels in). Putting lead onto into seats the clicked end in the clicked opening."""
    lead = _mul(_unit(from_found['d']), _nearer_end(axial_reach(part, from_point, from_kind, from_found)))
    into = _mul(_unit(to_found['d']), -_nearer_end(axial_reach(parent, to_point, to_kind, to_found)))
    return lead, into


def related(relation, from_origin, from_axis, to_origin, to_axis):
    """The parent frame the plain (coincident) joint should be given so that the part meets the parent the way `relation` says."""
    if relation == 'coincident':
        return to_origin, to_axis
    if relation == 'parallel':
        return from_origin, to_axis
    if relation == 'perpendicular':
        square = _sub(from_axis, _mul(to_axis, _dot(from_axis, to_axis)))
        return from_origin, _unit(square if _norm(square) > 1e-9 else _perpendicular(to_axis))
    if relation == 'pointOnPlane':
        return _add(from_origin, _mul(to_axis, _dot(_sub(to_origin, from_origin), to_axis))), to_axis
    if relation == 'lineOnPlane':     # the part's axis laid in the parent plane: turned square to its normal, its origin brought onto the plane
        square = _sub(from_axis, _mul(to_axis, _dot(from_axis, to_axis)))
        return _add(from_origin, _mul(to_axis, _dot(_sub(to_origin, from_origin), to_axis))), _unit(square if _norm(square) > 1e-9 else _perpendicular(to_axis))
    return _add(to_origin, _mul(to_axis, _dot(_sub(from_origin, to_origin), to_axis))), to_axis   # pointOnLine


def _tangent_plane(found, click):
    """A round face's tangent plane at the click, as a plane pick: (point on the skin, outward normal). The normal points out of the material: away
    from the axis on a pin or the cup's side, toward it in a hole."""
    radial = _sub(click, found['p'])
    radial = _sub(radial, _mul(_unit(found['d']), _dot(radial, _unit(found['d']))))
    if _norm(radial) <= 1e-9:      # _unit takes nothing shorter
        return None
    out = _unit(radial)
    foot = _sub(click, radial)
    return _add(foot, _mul(out, found['r'])), (out if found.get('outside', True) else _mul(out, -1.0))


def picked_frame(raw, from_body=None, tangent=False):
    """The joint inputs with the frames snapped onto what fromPoint and toPoint were picked on (fromEntity, toEntity, relation, flip), or `raw`
    itself when nothing is picked. The part side is found on `from_body` (else fromSolid, else solid), the parent side on parent.

    tangent (Mate, Mate many; hands-on HA-15, 2026-12-08): a flat face picked against a round face (a cylinder's side) is a tangent mate, as a CAD
    mate makes it: the round face is taken as its tangent plane at the click, so the flat face lies against the round one there. Without it the
    round face gave its axis, and a box's top face put onto a cup's axis turned the box round over the cup. The joints keep the axis: a hinge turns
    about the round face's axis."""
    from mtstudio.kernel.geometry_kernel import _direction, _point
    raw = on_part(on_parent(raw), from_body)
    from_kind, to_kind = _word(raw, 'fromEntity', SNAPS, 'point'), _word(raw, 'toEntity', SNAPS, 'point')
    relation = _word(raw, 'relation', RELATIONS, 'coincident')
    if from_kind == to_kind == 'point' and relation == 'coincident' and not raw.get('flip'):
        return raw
    ends = _word(raw, 'axisEnds', AXIS_ENDS, 'flip')
    from_axis = list(_direction([raw['fromNx'], raw['fromNy'], raw['fromNz']], 'from axis'))
    to_axis = list(_direction([raw['toNx'], raw['toNy'], raw['toNz']], 'to axis'))
    part = from_body or raw.get('fromSolid') or raw['solid']
    from_origin, from_axis, from_found = snapped_pick(part, raw['fromPoint'], from_kind, from_axis, 'fromPoint')
    to_origin, to_axis, to_found = snapped_pick(raw.get('parent'), raw['toPoint'], to_kind, to_axis, 'toPoint')
    if tangent and relation == 'coincident':
        flat = [found is not None and found['kind'] == 'plane' for found in (from_found, to_found)]
        cylinder = [kind == 'face' and found is not None and found.get('surface') == 'cylinder' for kind, found in ((from_kind, from_found), (to_kind, to_found))]
        if flat[0] and cylinder[1]:
            to_origin, to_axis = _tangent_plane(to_found, list(_point(raw['toPoint'], 'toPoint'))) or (to_origin, to_axis)
            to_found = None
        elif flat[1] and cylinder[0]:
            from_origin, from_axis = _tangent_plane(from_found, list(_point(raw['fromPoint'], 'fromPoint'))) or (from_origin, from_axis)
            from_found = None
    # what a Mate leaves open for a later one, as in any CAD program: two round faces may slide along their axis, two flat ones over each other. A rim
    # names a place on its axis, so it leaves nothing open. geometry_mate_check reads it (the shaft seated by a second mate was called broken).
    free = ''
    if tangent and relation == 'coincident' and from_kind == to_kind == 'face' and from_found is not None and to_found is not None:
        free = 'plane' if from_found['kind'] == to_found['kind'] == 'plane' else 'line' if is_round(from_found) and is_round(to_found) else ''
    if ends == 'picks' and is_round(from_found) and is_round(to_found):   # both picks name an axis: the clicks say which ends meet, flip is not used
        from_axis, to_axis = picked_axes(part, list(_point(raw['fromPoint'], 'fromPoint')), from_kind, from_found,
                                         raw['parent'], list(_point(raw['toPoint'], 'toPoint')), to_kind, to_found)
    elif raw.get('flip') and relation == 'coincident':
        from_axis = _mul(from_axis, -1.0)      # the part is turned over: a gap and an angle still run out of the parent's face (2026-12-14: plus went into it)
    elif raw.get('flip'):
        to_axis = _mul(to_axis, -1.0)
    to_origin, to_axis = related(relation, from_origin, from_axis, to_origin, to_axis)
    return {**raw, 'fromPoint': {'coordinates': from_origin}, 'fromNx': from_axis[0], 'fromNy': from_axis[1], 'fromNz': from_axis[2],
            'toPoint': {'coordinates': to_origin}, 'toNx': to_axis[0], 'toNy': to_axis[1], 'toNz': to_axis[2], **({'mateFree': free} if free else {})}


def on_parent(raw):
    """toFrame parent: toPoint (and the way it was picked) and the to axis, given in the parent's own coordinates, moved by the moves the parent
    was given (geometry_mechanism.moves_of: its joints, mates and placements), so the frame follows the parent (audit AS-020). toFrame world:
    `raw` as it is."""
    if _word(raw, 'toFrame', TO_FRAMES, 'world') != 'parent':
        return raw
    if raw.get('parent') is None:
        raise ValueError('toFrame parent puts the frame on the parent: give the parent it goes onto')
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _direction, _point
    from mtstudio.kernel.geometry_mechanism import moves_of
    pose, count = moves_of(raw['parent'])
    if count == 0:
        return raw
    def point(p):
        q = gp_Pnt(*p).Transformed(pose)
        return [q.X(), q.Y(), q.Z()]
    def way(d):
        q = gp_Dir(*_unit(list(d))).Transformed(pose)
        return [q.X(), q.Y(), q.Z()]
    value = raw['toPoint']
    carried = value.get('direction') if isinstance(value, dict) else None
    moved_point = {**({'face': value['face']} if isinstance(value, dict) and value.get('face') else {}), 'coordinates': point(_point(value, 'toPoint')), **({'direction': way(carried)} if carried else {})}
    axis = way(_direction([raw.get('toNx', 0.0), raw.get('toNy', 0.0), raw.get('toNz', 1.0)], 'to axis'))
    return {**raw, 'toPoint': moved_point, 'toNx': axis[0], 'toNy': axis[1], 'toNz': axis[2], 'toFrame': 'world'}


def on_part(raw, body=None):
    """fromFrame part: fromPoint (and the way it was picked) and the from axis, given in the part's own coordinates, moved by the moves the part was
    given before this mate. So where the part was set down beforehand means nothing: changing that place made the mate find another face and turn
    the part over (gap audit GAP-090, 2026-12-13). fromFrame world: `raw` as it is."""
    if _word(raw, 'fromFrame', FROM_FRAMES, 'world') != 'part':
        return raw
    part = body or raw.get('fromSolid') or raw.get('solid') or (raw.get('solids') or [None])[0]
    point, way = own_frame(part)
    axis = [raw.get('fromNx', 0.0), raw.get('fromNy', 0.0), raw.get('fromNz', 1.0)]
    placed = {**raw, 'fromPoint': point(raw['fromPoint'], 'fromPoint'), 'fromFrame': 'world'}
    if 'fromNx' in raw:
        from mtstudio.kernel.geometry_kernel import _direction
        placed.update(zip(('fromNx', 'fromNy', 'fromNz'), way(_direction(axis, 'from axis'))))
    return placed


def own_frame(solid):
    """(a picked point, a direction) given in a part's own coordinates, taken to where the part stands: two functions."""
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.geometry_mechanism import moves_of
    pose, count = moves_of(solid)

    def way(d):
        if not count:
            return list(d)
        q = gp_Dir(*_unit(list(d))).Transformed(pose)
        return [q.X(), q.Y(), q.Z()]

    def point(value, what):
        if not count:
            return value
        q = gp_Pnt(*_point(value, what)).Transformed(pose)
        kept = {key: item for key, item in value.items() if key not in ('coordinates', 'direction')} if isinstance(value, dict) else {}
        carried = value.get('direction') if isinstance(value, dict) else None
        return {**kept, 'coordinates': [q.X(), q.Y(), q.Z()], **({'direction': way(carried)} if carried else {})}
    return point, way


def frame_wrap(impl):
    """fromEntity, toEntity, parent, relation and flip on a frame joint (rigid, revolute, slider, cylindrical, ball, planar, pin-slot), and solids:
    a part made of several bodies. The frame is found once (a face or edge pick on the body of the part nearest it, else on the first body), then
    every body is moved by the same joint, so each carries the joint's step and the motion reads them as one part. Gives {solid, solids}."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _point, shape_of
        from mtstudio.kernel.named_faces import joint_asks, line_of, placed_on, resolve
        line = line_of(raw)      # both faces by name: a mate line
        raw = resolve(raw)
        bodies, lead = _bodies(raw)
        if not bodies:
            raise ValueError('The joint needs the part to move: solid (one body) or solids (a part made of several bodies)')
        raw = on_part(raw, bodies[lead])
        anchor = bodies[lead]
        if raw.get('solid') is None and len(bodies) > 1 and _word(raw, 'fromEntity', SNAPS, 'point') != 'point':
            at = list(_point(raw['fromPoint'], 'fromPoint'))
            anchor = min(bodies, key=lambda body: _distance(shape_of(body), at))
        frame = picked_frame({**raw, 'solid': anchor})
        if line:
            frame = placed_on(frame, anchor, raw['parent'], raw.get('along'))
        elif raw.get('along') is not None:
            raise ValueError('along goes with two faces given by name: fromPoint = Face("side"), toPoint = Face("top")')
        moved_bodies = []
        for body in bodies:
            moved_bodies.append(impl({**frame, 'solid': body}))   # a frame joint's implementation gives the moved solid
        if line:
            kind = 'revolute' if 'angleMin' in raw else 'slider' if 'offsetMin' in raw else 'rigid'
            moved_bodies[lead] = joint_asks(moved_bodies[lead], bodies[lead], raw['parent'], frame, kind, line, raw)
        if float(raw.get('offset') or 0.0) < 0 and raw.get('parent') is not None:      # DM-125: an offset that puts the part into its parent is told
            from mtstudio.kernel.geometry_mate_check import overlap_note
            moved_bodies = [overlap_note(body, raw['parent'], 'the offset is negative. Give it the other sign, or turn Faces against each other (flip) over')
                            for body in moved_bodies]
        return {'solid': moved_bodies[lead], 'solids': moved_bodies}
    return run


def _bodies(raw):
    """The bodies a mate or joint moves as one part, and which of them is the part clicked (`solid`). `solids` keeps its order, so the bodies of a
    sub-assembly keep their numbers after the mate; a clicked part that is not in the list comes first (gap audit AS-003, 2026-12-13)."""
    bodies, picked = list(raw.get('solids') or []), raw.get('solid')
    if picked is None:
        return bodies, 0
    for index, body in enumerate(bodies):
        if body is picked or body == picked:
            return bodies, index
    return [picked, *bodies], 0


def held_together(bodies, moved_bodies, lead):
    """A grounded part anywhere among the bodies holds all of them where they are, as it holds itself."""
    from mtstudio.kernel.geometry_mate_check import held_where_fixed
    held = [held_where_fixed(body, moved) for body, moved in zip(bodies, moved_bodies)]
    if not any(row is not None for row in held):
        return moved_bodies
    said = next(row for row in held if row is not None)
    return [row if row is not None else {**body, 'warnings': [*(body.get('warnings') or []), *(said.get('warnings') or [])]} if index == lead else body
            for index, (body, row) in enumerate(zip(bodies, held))]


def mate_frame_wrap(impl):
    """The frame-joint picks on Mate (MateSolid): the same snapping, without the joints' grounded-part guard (a component is placed by a mate).
    One solid in, one out (Mate many, MateSolids, is the list form)."""
    def run(raw):
        from mtstudio.kernel.geometry_mate_check import overlap_note
        from mtstudio.kernel.named_faces import resolve
        raw = resolve(raw)
        bodies, lead = _bodies(raw)      # a sub-assembly moves as a whole with the part clicked (AS-003)
        frame = picked_frame(raw, tangent=True)
        placed = [impl({**frame, 'solid': body}) for body in bodies]
        placed = [done.get('solid', done) if isinstance(done.get('solid'), dict) else done for done in placed]
        kept = held_together(bodies, placed, lead) if raw.get('parent') is not None else placed
        if kept is placed:
            kept = [overlap_note(body, raw.get('parent')) for body in placed]     # a part left inside its parent is told (hands-on HA-15)
        return {'solid': kept[lead], 'solids': kept}
    return run


def mate_solids(raw):
    """Mate many (MateSolids): every solid of the list put by one frame onto the parent's. The frame is found once, on the part the part-side
    pick lies on (fromSolid; else, for a face or edge pick, the solid of the list nearest the pick), so the list moves as one rigid group."""
    from mtstudio.kernel.geometry_kernel import _point, op_mate, shape_of
    solids = list(raw.get('solids') or [])
    if not solids:
        raise ValueError('Mate many needs the parts to move (solids)')
    from mtstudio.kernel.named_faces import resolve
    raw = on_part(resolve(raw))
    body = raw.get('fromSolid')
    if body is None and _word(raw, 'fromEntity', SNAPS, 'point') != 'point':
        at = list(_point(raw['fromPoint'], 'fromPoint'))
        body = min(solids, key=lambda solid: _distance(shape_of(solid), at))
    frame = picked_frame({**raw, 'solid': solids[0]}, body, tangent=True)
    from mtstudio.kernel.geometry_mate_check import held_where_fixed
    placed = [op_mate({**frame, 'solid': solid}) for solid in solids]
    return {'mated': [held_where_fixed(solid, done) or done for solid, done in zip(solids, placed)] if raw.get('parent') is not None else placed}


# ---------------------------------------------------------------- joint origins
def joint_origin_wrap(impl):
    """snap (point | face | edge) and an X direction (xx, xy, xz; all 0 = none) on a joint origin."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        kind = _word(raw, 'snap', SNAPS, 'point')
        at = raw['at']
        if kind != 'point':
            origin, axis = snapped(raw['solid'], at, kind, [0.0, 0.0, 1.0], 'at')
            at = {'coordinates': origin, 'direction': axis}
        result = impl({**raw, 'at': at})
        x = [_num(raw.get(key, 0.0) or 0.0, key) for key in ('xx', 'xy', 'xz')]
        if _norm(x) <= 1e-12:
            return result
        record = result['solid']['ports'][-1]
        z = _unit(record['direction'])
        square = _sub(x, _mul(z, _dot(x, z)))
        if _norm(square) <= 1e-9:
            raise ValueError('The X direction of a joint origin must not lie along its axis')
        record = {**record, 'xDirection': _unit(square)}
        solid = {**result['solid'], 'ports': [*result['solid']['ports'][:-1], record]}
        return {'solid': solid, 'point': {**result['point'], 'xDirection': record['xDirection']}}
    return run


EXTRA_KINDS = ('ball', 'planar', 'pinSlot')


def origin_joint_wrap(impl):
    """OriginJoint: also ball, planar and pinSlot joints at named origins, the relations, and X directions lined up when both origins have one."""
    def run(raw):
        from mtstudio.kernel import geometry_mechanism as mechanism
        kind = str(raw.get('kind') or 'rigid').strip()
        relation = _word(raw, 'relation', RELATIONS, 'coincident')
        mine = mechanism._origin_named(raw['solid'], raw.get('origin'), 'part')
        theirs = mechanism._origin_named(raw['parent'], raw.get('parentOrigin'), 'parent')
        lined = bool(mine.get('xDirection') and theirs.get('xDirection'))
        if kind not in EXTRA_KINDS and relation == 'coincident' and not lined:
            return impl(raw)
        to_axis = list(theirs['direction'])
        if raw.get('flip') and relation == 'coincident':
            mine = {**mine, 'direction': _mul(mine['direction'], -1.0)}      # the part is turned over, as in picked_frame
        elif raw.get('flip'):
            to_axis = _mul(to_axis, -1.0)
        to_origin, to_axis = related(relation, list(mine['position']), list(mine['direction']), list(theirs['position']), to_axis)
        frame = {'fromPoint': {'coordinates': list(mine['position'])}, 'fromNx': mine['direction'][0], 'fromNy': mine['direction'][1], 'fromNz': mine['direction'][2],
                 'toPoint': {'coordinates': to_origin}, 'toNx': to_axis[0], 'toNy': to_axis[1], 'toNz': to_axis[2]}
        base = dict(raw)
        if lined:   # turn the part about its own axis first so that, once its axis is on the parent's, the X directions agree
            base['solid'] = _x_lined(raw['solid'], mine, theirs, to_axis)
        if kind in EXTRA_KINDS:
            keys = {'ball': ('tilt', 'heading', 'spin', 'coneAngle', 'spinMin', 'spinMax'),
                    'planar': ('offsetX', 'offsetY', 'angle', 'offsetXMin', 'offsetXMax', 'offsetYMin', 'offsetYMax', 'angleMin', 'angleMax'),
                    'pinSlot': ('slotX', 'slotY', 'slotZ', 'angle', 'angleMin', 'angleMax', 'offset', 'offsetMin', 'offsetMax')}[kind]
            joint = {'ball': mechanism.ball_joint, 'planar': mechanism.planar_joint, 'pinSlot': mechanism.pin_slot_joint}[kind]
            return joint({'solid': base['solid'], **{key: raw[key] for key in keys if raw.get(key) is not None}, **frame})
        from mtstudio.kernel.geometry_assembly import joint
        if kind.lower() not in ('rigid', 'revolute', 'slider', 'cylindrical'):
            raise ValueError('kind must be one of: rigid, revolute, slider, cylindrical, ball, planar, pinSlot')
        keys = ('angle', 'angleMin', 'angleMax', 'offset', 'offsetMin', 'offsetMax')
        return joint(kind.lower())({'solid': base['solid'], **{key: raw[key] for key in keys if key in raw}, **frame})
    return run


def _x_lined(solid, mine, theirs, to_axis):
    """The part turned about its origin's axis so that the joint's axis-onto-axis turn then carries its X direction onto the parent's."""
    from mtstudio.kernel.geometry_mechanism import _mate_trsf, _apply_vector, _rotation, moved
    trsf = _mate_trsf(list(mine['position']), list(mine['direction']), list(theirs['position']), list(to_axis))
    carried = _unit(_apply_vector(trsf, list(mine['xDirection'])))
    target = _unit(list(theirs['xDirection']))
    axis = _unit(list(to_axis))
    target = _sub(target, _mul(axis, _dot(target, axis)))
    if _norm(target) <= 1e-9:
        return solid
    target = _unit(target)
    angle = math.atan2(_dot(_cross(carried, target), axis), _dot(carried, target))
    return moved(solid, _rotation(list(mine['position']), list(mine['direction']), angle))


# ---------------------------------------------------------------- as-built joints: rigid and cylindrical too
def as_built_wrap(impl):
    def run(raw):
        kind = str(raw.get('kind') or 'revolute').strip().lower()
        if kind == 'rigid':
            result = dict(raw['solid'])
        elif kind == 'cylindrical':
            turned = impl({**raw, 'kind': 'revolute'})
            result = impl({**raw, 'kind': 'slider', 'solid': turned})
        else:
            result = impl(raw)
        if raw.get('parentRest') and not raw.get('parent'):
            raise ValueError('Select the current parent occurrence for this reference pose')
        if raw.get('parent'):
            from mtstudio.kernel.geometry_mechanism import moves_of, moved
            pose, _ = moves_of(raw['parent'])
            if raw.get('parentRest'):
                reference, _ = moves_of(raw['parentRest'])
                pose = pose.Multiplied(reference.Inverted())
            return moved(result, pose)
        return result
    return run


# ---------------------------------------------------------------- gear: ratio from two radii, reverse
def gear_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        driver, follower = _num(raw.get('driverRadius') or 0.0, 'driverRadius'), _num(raw.get('followerRadius') or 0.0, 'followerRadius')
        changed = dict(raw)
        if driver or follower:
            if driver <= 0 or follower <= 0:
                raise ValueError('Give both radii (driverRadius and followerRadius, the pitch circles) to set the ratio from them, or neither')
            changed['ratio'] = driver / follower
        if raw.get('reverse'):
            changed['ratio'] = -_num(changed.get('ratio', 1.0), 'ratio')
        return impl(changed)
    return run


# ---------------------------------------------------------------- cam: knife, roller or flat follower, flip
FOLLOWERS = ('knife', 'roller', 'flat')


def _distance(shape, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    measure = true_distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    if not measure.IsDone():
        raise ValueError('The distance to the cam could not be measured')
    return measure.Value()


def _roller_reach(shape, start, direction, radius, knife):
    """How far along the follower line the centre of a roller of `radius` sits when it rests on the cam: the farthest point whose distance to
    the cam is the radius (found by stepping out from the knife-edge contact, then halving)."""
    room = lambda along: _distance(shape, _add(start, _mul(direction, along))) - radius      # how far the roller stands clear at `along`
    low, step = knife, radius / 4
    high, below, above = low + step, -radius, room(low + step)
    while above < -1e-12:
        low, below, high = high, above, high + step
        if high - knife > 1000 * radius:
            raise ValueError('The roller never comes clear of the cam along the follower line')
        above = room(high)
    kept = 0      # false position, halving the weight of an end that stays (Illinois): some eight measurements, where halving the way takes 60
    for _ in range(60):
        if above <= 1e-12 or high - low < 1e-12:
            break
        middle = min(max((low * above - high * below) / (above - below), low), high)
        now = room(middle)
        if abs(now) < 1e-11:
            return middle
        if now < 0:
            low, below, above, kept = middle, now, above / 2 if kept < 0 else above, -1
        else:
            high, above, below, kept = middle, now, below / 2 if kept > 0 else below, 1
    return high


def _flat_reach(shape, start, direction):
    """How far along the follower line a flat face square to it rests on the cam: the cam's farthest extent along the line."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    far = 1e3
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*_add(start, _mul(direction, far))), gp_Dir(*direction)), -1e4, 1e4, -1e4, 1e4).Face()
    measure = true_distance(plane, shape)
    if not measure.IsDone():
        raise ValueError('The flat follower could not be rested on the cam')
    touch = measure.PointOnShape2(1)
    return far - measure.Value(), [touch.X(), touch.Y(), touch.Z()]


def cam_wrap(impl):
    """followerType knife (default) | roller | flat with followerRadius, and flip (the follower comes from the other end of its line)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _line, _num, shape_of
        from mtstudio.kernel.geometry_mechanism import _apply_point, _apply_vector, _reach_along, _rotation, _translation, moved, DEG
        kind = _word(raw, 'followerType', FOLLOWERS, 'knife')
        changed = dict(raw)
        if raw.get('flip'):
            start, end = _line(raw['follower'], 'follower')
            changed['follower'] = {'startPoint': {'coordinates': list(end)}, 'endPoint': {'coordinates': list(start)}}
        if kind == 'knife':
            return impl(changed)
        radius = _num(raw.get('followerRadius') or 0.0, 'followerRadius')
        if radius <= 0:
            raise ValueError(f'A {kind} follower needs its radius (followerRadius): the roller radius, or half the width of the flat face')
        from mtstudio.kernel.geometry_mechanism import cam_shape
        cam = cam_shape(raw)
        axis_start, axis_end = _line(raw['camAxis'], 'camAxis')
        axis_dir = _unit(_sub(list(axis_end), list(axis_start)))
        start, end = _line(changed['follower'], 'follower')
        start, direction = list(start), _unit(_sub(list(end), list(start)))
        angle = _num(raw.get('camAngle', 0.0), 'camAngle')

        def reach(turn):
            back = _rotation(list(axis_start), axis_dir, -turn)
            here, along = _apply_point(back, start), _apply_vector(back, direction)
            if kind == 'flat':
                value, touch = _flat_reach(cam, here, along)
                off = _sub(touch, here)
                off = _sub(off, _mul(along, _dot(off, along)))
                off = _sub(off, _mul(axis_dir, _dot(off, axis_dir)))   # across the face, in the plane the cam turns in
                if _norm(off) > radius + 1e-9:
                    raise ValueError(f'At a cam angle of {turn * DEG:g} deg the cam touches the flat follower outside its face: make followerRadius larger')
                return value
            knife = _reach_along(cam, here, along)
            if knife is None:
                raise ValueError(f'At a cam angle of {turn * DEG:g} deg the follower line misses the cam')
            return _roller_reach(cam, here, along, radius, knife)
        lift = reach(angle) - reach(0.0)
        return {'solid': moved(raw['solid'], _translation(_mul(direction, lift))), 'lift': lift}
    return run


# ---------------------------------------------------------------- exploded views: own direction and distance, ordered steps
def explode_wrap(impl):
    """direction vector moves the part along (dx, dy, dz) by `distance`; step (1, 2, ...) puts the part in an ordered explosion and `progress`
    says how many steps are shown (a fraction moves that step part way). step 0 (default) is always shown in full."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, _transformed
        if raw.get('shown') is False:
            return dict(raw['solid'])
        step, progress = int(_num(raw.get('step') or 0, 'step')), raw.get('progress')
        share = 1.0
        if step > 0 and progress is not None:
            share = min(1.0, max(0.0, _num(progress, 'progress') - (step - 1)))
        if str(raw.get('direction') or '').strip().lower() == 'vector':
            vector = [_num(raw.get(key, 0.0) or 0.0, key) for key in ('dx', 'dy', 'dz')]
            if _norm(vector) <= 1e-12:
                raise ValueError('direction vector needs dx, dy, dz: the way this part moves out')
            distance = _num(raw.get('distance') or 0.0, 'distance')
            result = _transformed(raw['solid'], kind='translate', vector=_mul(_unit(vector), distance * share))
        else:
            result = impl(raw if share >= 1.0 else {**raw, 'factor': _num(raw['factor'], 'factor') * share})
        ends = [[(v[i] + v[i+3]) / 2 for i in range(3)] for v in (raw['solid']['bounds'], result['bounds'])]
        turn = _num(raw.get('turn') or 0.0, 'turn') * share
        if abs(turn) > 1e-12:            # audit AS-022 (2026-12-09): a step also turns the part about its own middle, about the axis (turnNx, turnNy, turnNz)
            axis = [_num(raw.get(key, default) if raw.get(key) is not None else default, key) for key, default in (('turnNx', 0.0), ('turnNy', 0.0), ('turnNz', 1.0))]
            if _norm(axis) <= 1e-12:
                raise ValueError('turn needs an axis: turnNx, turnNy, turnNz')
            middle = ends[1]
            result = _transformed(result, kind='rotate', axis_start=list(middle), axis_end=_add(middle, _unit(axis)), angle=turn)
        if raw.get('trail') is not False:
            if _norm(_sub(*ends)) > 1e-9:
                result = {**result, 'explodeTrail': ends}
        return result
    return run


def explode_trail(raw):
    """The trail of an exploded part: the line from the middle of the part as designed to the middle of it exploded (drawn as a dashed line in a
    drawing or the 3D view, to show where a part goes back)."""
    a, b = raw['solid'].get('bounds'), raw['exploded'].get('bounds')
    if not a or not b:
        raise ValueError('The parts have no extent to draw a trail between')
    start, end = [(a[i] + a[i + 3]) / 2 for i in range(3)], [(b[i] + b[i + 3]) / 2 for i in range(3)]
    from mtstudio.kernel.geometry_construct import line_value
    length = _norm(_sub(end, start))
    if length <= 1e-9:   # not moved (an explosion at progress 0): a stub a micrometre long, so the trail still draws, with length 0
        return {'line': line_value(start, _add(start, [0.0, 0.0, 1e-6])), 'length': 0.0}
    return {'line': line_value(start, end), 'length': length}
