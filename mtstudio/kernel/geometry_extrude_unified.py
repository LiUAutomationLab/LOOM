"""One Extrude with end conditions (Audit PF-001, PF-002, PF-004, 2026-12-08): the class Geometry.Solids.Extrude.

The older extrude and cut classes each did one end condition (Extrude to face, Extrude thin, Cut through all ...), so some combinations could
not be made at all: a thin wall up to a face, a draft up to a body, an up-to end on the second side. This operation takes them apart into
choices that combine, as SolidWorks' Boss-Extrude and Cut-Extrude do:

* From: the sketch plane, an offset from it, or another plane (the profile carried through to it).
* Direction 1: an end condition (blind, through all, up to next, up to vertex, up to face, offset from surface, up to body, up to plane, mid
  plane), with its own draft angle.
* Direction 2 (end2 not "none"): an end condition of its own the other way, with its own draft angle.
* Thin: the outline made into a wall, inside, centred, outside or both.
* Operation: new body, join, cut or intersect with the target bodies (geometry_feature_options.apply_operation, as every extrude does).

Nothing new is built in Open CASCADE here: each side is made by the operations the older classes call (a straight extrusion, Extrude drafted,
Extrude thin), long enough to reach its end, and an up-to end trims that long tool the way the older up-to operations trim their prism
(geometry_upto): split by the face, the room before the body, the run of material nearest the profile, a half-space at a plane. So a thin
wall or a draft works with every end condition, and the older classes, which stay as they are, give the same solids for the cases they had.
"""
from __future__ import annotations

import math

ENDS = ('blind', 'through all', 'up to next', 'up to vertex', 'up to face', 'offset from surface', 'up to body', 'up to plane', 'mid plane')
ENDS2 = ('none',) + tuple(end for end in ENDS if end != 'mid plane')
FROMS = ('sketch plane', 'offset', 'plane', 'vertex', 'surface')     # vertex and surface: Audit PF-042
TOLERANCE = 1e-9


def _word(raw, key, allowed, default):
    text = str(raw.get(key) or default).strip().strip('"').lower()
    if text not in allowed:
        raise ValueError(f"{key} must be one of: {', '.join(allowed)}")
    return text


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _outline(profile):
    """Points round the profile's outline and its size, to work out how far an end lies (a plane, a start plane) across the whole profile."""
    points, extra = [], 0.0
    for loop in profile.get('loops') or []:
        for segment in loop:
            for key in ('a', 'b', 'm', 'center'):
                if isinstance(segment.get(key), (list, tuple)) and len(segment[key]) == 3:
                    points.append([float(c) for c in segment[key]])
            for pole in segment.get('poles') or []:
                if isinstance(pole, (list, tuple)) and len(pole) == 3:
                    points.append([float(c) for c in pole])
            radius = segment.get('radius') or segment.get('major') or 0.0
            if isinstance(radius, (int, float)):
                extra = max(extra, float(radius))
    for sample in (profile.get('samples') or [])[:1]:
        points.extend([float(c) for c in p] for p in sample)
    if not points:
        raise ValueError('The profile has no outline')
    size = max((math.dist(p, q) for p in points for q in points[:16]), default=0.0) + 2 * extra
    return points, max(size, 1e-6), extra


def _bodies_of(raw, what):
    """The bodies an end condition reads: upTo when it is given, else the target bodies."""
    bodies = [solid for solid in (raw.get('upTo') or []) if isinstance(solid, dict)]
    if not bodies:
        bodies = [solid for solid in (raw.get('targets') or []) if isinstance(solid, dict)]
    if not bodies:
        raise ValueError(f'{what} needs a body to reach: pick it in Up to body, or pick the target bodies (Merge result)')
    return bodies


def _corners(solids):
    corners = []
    for solid in solids:
        bounds = solid.get('bounds')
        if not bounds or len(bounds) < 6:
            from mtstudio.kernel.geometry_bodies import _limits
            from mtstudio.kernel.geometry_kernel import build_shape, spec_of
            bounds = _limits([build_shape(spec_of(solid))])
        corners += [[bounds[i] for i in pick] for pick in ((0, 1, 2), (3, 1, 2), (0, 4, 2), (3, 4, 2), (0, 1, 5), (3, 1, 5), (0, 4, 5), (3, 4, 5))]
    return corners


def _reach(solids, start, direction, what):
    """How far along `direction` from `start` the far side of the bodies lies, with a margin: the length of a tool that goes past them all."""
    along = [_dot([c[i] - start[i] for i in range(3)], direction) for c in _corners(solids)]
    high, low = max(along), min(along)
    if high <= TOLERANCE:
        raise ValueError(f'{what}: the body lies behind the profile that way, so there is nothing to reach. Tick Reverse, or use the other direction')
    return high + 0.1 * max(high - low, 1e-3) + 1e-4


class _Extrude:
    def __init__(self, raw):
        from mtstudio.kernel.geometry_extrude_options import _profile_for_sketch
        from mtstudio.kernel.geometry_kernel import _num, _point, _unit
        from mtstudio.kernel.geometry_upto import flag
        self.raw = raw
        self.profile, self.plane = _profile_for_sketch(raw['profile'], raw['plane'])
        self.normal = list(_unit(raw['plane']['normal'], 'Extrusion'))
        self.sign = -1.0 if flag(raw.get('reverse')) else 1.0
        self.origin = [float(c) for c in raw['plane'].get('origin') or [0.0, 0.0, 0.0]]
        self.start = _word(raw, 'from', FROMS, 'sketch plane')
        self.shift = 0.0
        if self.start == 'offset':     # the extrusion starts that far off the sketch plane along its normal, as startOffset does
            self.shift = _num(raw.get('fromOffset', 0.0) or 0.0, 'fromOffset')
        if self.start == 'vertex':     # Audit PF-042: from the plane through a vertex square to the normal, an offset worked out
            vertex = [list(_point(point, 'fromVertex')) for point in raw.get('fromVertex') or []]
            if len(vertex) != 1:
                raise ValueError('From vertex: pick one vertex or point to start at (fromVertex)')
            self.shift = _dot([vertex[0][i] - self.origin[i] for i in range(3)], self.normal)
        if self.start == 'plane' and _word(raw, 'depthFrom', ('sketch plane', 'start'), 'sketch plane') == 'start':
            # Audit PF-001 (round 3): depths measured from the start plane, as SolidWorks' From plane does, so Direction 1 and Direction 2
            # each start there. A start plane square to the extrusion is a start offset (worked out); a tilted one has no one depth to start
            # at, so it keeps the depths from the sketch plane (depthFrom sketch plane)
            planes = [plane for plane in raw.get('fromPlane') or [] if isinstance(plane, dict)]
            if len(planes) != 1:
                raise ValueError('From plane: pick one plane (or face plane) to start on')
            at, across = [float(c) for c in planes[0].get('origin') or [0.0, 0.0, 0.0]], list(_unit(planes[0]['normal'], 'fromPlane'))
            if abs(abs(_dot(across, self.normal)) - 1.0) > 1e-7:
                raise ValueError('Depth from the start works for a start plane parallel to the sketch: choose such a plane, or measure the '
                                 'depth from the sketch plane (depthFrom)')
            self.shift = _dot([at[i] - self.origin[i] for i in range(3)], across) / _dot(self.normal, across)
            self.start = 'offset'
        self.base = [self.origin[i] + self.shift * self.normal[i] for i in range(3)]
        # Audit PF-043: the direction of extrusion along a line, an edge or a round face's axis instead of the sketch normal
        self.along = None
        if raw.get('alongAxis') not in (None, '', []) or raw.get('alongAt'):
            from mtstudio.kernel.geometry_extrude_surface import sweep_direction
            given = {'directionFrom': 'line or edge', 'axis': raw.get('alongAxis'), 'axisAt': raw.get('alongAt') or [],
                     'axisSolid': raw.get('alongSolid') if isinstance(raw.get('alongSolid'), dict) else _first_body(raw)}
            self.along = list(sweep_direction({key: value for key, value in given.items() if value not in (None, '', [])}))
            if abs(_dot(self.along, self.normal)) < 1e-6:
                raise ValueError('The direction of extrusion lies in the sketch plane, so the profile would sweep no volume: pick a line or edge that '
                                 'crosses the plane')
        self.dir = self.along or self.normal
        self.thin = flag(raw.get('thin'))
        if self.thin:
            self.wall = _num(raw.get('wall', 0.002), 'wall', positive=True)
            from mtstudio.kernel.geometry_feature_options import THIN_SIDES
            self.wall_side = _word(raw, 'wallSide', THIN_SIDES, 'inside')
            self.wall2 = _num(raw.get('wall2', 0.0) or 0.0, 'wall2', nonnegative=True)

    # ---------------------------------------------------------------- the straight, drafted or thin piece from the sketch plane
    def blind(self, signed, draft):
        """The profile extruded `signed` along the plane normal from the sketch plane (negative: the other way): straight, with its walls
        drafted by `draft`, or a thin wall. These are the operations Extrude, Extrude drafted and Extrude thin call."""
        from mtstudio.kernel.geometry_kernel import KERNEL, _extrude_by
        if abs(signed) <= TOLERANCE:
            raise ValueError('Extrusion requires a nonzero distance')
        if self.along:      # along a picked direction (PF-043): the profile swept straight along it, `signed` measured along it
            if self.thin or abs(draft) > 1e-12:
                raise ValueError('A thin wall or a draft along a picked direction is not made yet: clear the direction, the draft or Thin')
            from mtstudio.kernel.geometry_kernel import native_solid
            return native_solid({'op': 'sketch_extrude', 'loops': self.profile['loops'], 'normal': self.profile['normal'],
                                 'vector': [c * signed for c in self.along]})
        if self.thin and abs(draft) > 1e-12:      # Audit PF-001 (round 3): both faces of the wall drafted alike
            from mtstudio.kernel.geometry_round3_features import thin_draft
            return thin_draft(self.raw['profile'], self.raw['plane'], signed, draft, self.wall, self.wall_side, self.wall2)
        if self.thin:
            return KERNEL['extrudeThin'][3]({'profile': self.raw['profile'], 'plane': self.raw['plane'], 'distance': signed, 'wall': self.wall,
                                             'side': self.wall_side, 'wall2': self.wall2})
        if abs(draft) > 1e-12:
            return KERNEL['extrudeDrafted'][3]({'profile': self.raw['profile'], 'plane': self.raw['plane'], 'distance': signed, 'angle': draft})
        return _extrude_by(self.raw['profile'], self.raw['plane'], signed)

    def placed(self, solid):
        from mtstudio.kernel.geometry_kernel import _transformed
        if abs(self.shift) <= 1e-12:
            return solid
        return _transformed(solid, kind='translate', vector=[c * self.shift for c in self.normal])

    # ---------------------------------------------------------------- one direction
    def side(self, number, way):
        """The tool of one direction: `way` is +1 or -1 along the plane normal."""
        from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, spec_of
        raw, suffix = self.raw, '' if number == 1 else '2'
        end = _word(raw, 'end' + suffix, ENDS if number == 1 else ENDS2, 'blind' if number == 1 else 'none')
        draft = _num(raw.get('draft' + suffix, 0.0) or 0.0, 'draft' + suffix)
        what = f'Direction {number} ({end})'
        direction = [way * c for c in self.dir]
        if end in ('blind', 'mid plane'):
            depth = _num(raw.get('distance' + suffix), 'distance' + suffix)
            if depth <= TOLERANCE:
                raise ValueError(f'{what}: the depth must be more than zero (Reverse turns it the other way)')
            if end == 'mid plane':      # half each way from the sketch plane, both drafted by the one angle (Extrude both ways)
                one, two = self.blind(depth / 2, draft), self.blind(-depth / 2, draft)
                return self.placed(native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(one), 'b': spec_of(two)}))
            return self.placed(self.blind(way * depth, draft))
        if end == 'through all':
            return self.placed(self.blind(way * _reach(_bodies_of(raw, what), self.base, direction, what), draft))
        offset = _num(raw.get('offset' + suffix, 0.0) or 0.0, 'offset' + suffix)
        if end == 'up to vertex':      # the end on the plane through the point square to the extrusion: a depth (Extrude to point)
            vertex = [list(_point(point, 'vertex' + suffix)) for point in raw.get('vertex' + suffix) or []]
            if len(vertex) != 1:
                raise ValueError(f'{what}: pick one vertex or point to extrude up to')
            depth = _dot([vertex[0][i] - self.base[i] for i in range(3)], direction) + offset
            if depth <= TOLERANCE:
                raise ValueError(f'{what}: the vertex lies behind the profile that way. Tick Reverse, or use the other direction')
            return self.placed(self.blind(way * depth, draft))
        if end == 'up to plane':
            return self.to_plane(number, way, draft, offset, what)
        bodies = _bodies_of(raw, what)
        if end in ('up to face', 'offset from surface'):
            near = [list(_point(point, 'at' + suffix)) for point in raw.get('at' + suffix) or []]
            if not near:
                raise ValueError(f'{what}: name the face to go up to: pick a point on it')
            holder = bodies[0]      # the body that holds the face: Up to body, else the first target
            reach = _reach([holder], self.base, direction, what) + abs(offset)
            spec = {'mode': 'face', 'solid': spec_of(holder), 'near': near}
            from mtstudio.kernel.geometry_kernel import _facing_of
            facing = _facing_of(raw.get('at' + suffix))
            if facing:
                spec['facing'] = facing
            if abs(offset) > 1e-12:
                spec['offset'] = offset
            from mtstudio.kernel.geometry_part_feature_options import offset_options
            offset_options(raw, spec)      # Audit PF-041: a true offset of the face (offsetMode), and the offset flipped
        elif end == 'up to body':
            if not [solid for solid in (raw.get('upTo') or []) if isinstance(solid, dict)]:
                raise ValueError(f'{what}: pick the body to stop at (Up to body)')
            reach = _reach(bodies, self.base, direction, what) + abs(offset)
            spec = {'mode': 'room', 'solid': self.joined(bodies)}
        else:      # up to next: the room before the next face, or for a cut the run of material nearest the profile (Cut up to next)
            reach = _reach(bodies, self.base, direction, what) + abs(offset)
            from mtstudio.kernel.geometry_feature_options import operation_of
            spec = {'mode': 'runs' if operation_of(raw) == 'cut' else 'room', 'solid': self.joined(bodies)}
        if spec['mode'] == 'room' and abs(offset) > 1e-12:     # Audit PF-020: an offset on up to next / up to body, the faces moved that far
            spec['offset'] = offset
        long = self.placed(self.blind(way * reach, draft))
        return native_solid({'op': 'pf1_extrude_end', 'tool': spec_of(long), **spec, 'loops': self.profile['loops'], 'profileNormal': self.profile['normal'],
                             'shift': [c * self.shift for c in self.normal], 'direction': direction, 'origin': self.base, 'reach': reach, 'what': what})

    def joined(self, bodies):
        from mtstudio.kernel.geometry_kernel import spec_of
        spec = spec_of(bodies[0])
        for solid in bodies[1:]:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_of(solid), 'bodies': True}
        return spec

    def to_plane(self, number, way, draft, offset, what):
        """Up to a plane: a long tool cut off by the plane (moved `offset` past it), so a tilted plane gives a tilted end."""
        from mtstudio.kernel.geometry_kernel import _unit, native_solid, spec_of
        suffix = '' if number == 1 else '2'
        planes = [plane for plane in self.raw.get('toPlane' + suffix) or [] if isinstance(plane, dict)]
        if len(planes) != 1:
            raise ValueError(f'{what}: pick one plane to extrude up to')
        target, m = [float(c) for c in planes[0].get('origin') or [0.0, 0.0, 0.0]], list(_unit(planes[0]['normal'], 'Target plane'))
        direction = [way * c for c in self.dir]
        across = _dot(direction, m)
        if abs(across) < 1e-6:
            raise ValueError(f'{what}: the plane is parallel to the extrusion, so it is never reached. Choose a plane that crosses it')
        points, size, extra = _outline(self.profile)
        shift = [c * self.shift for c in self.normal]
        reaches = [_dot([target[i] - p[i] - shift[i] for i in range(3)], m) / across for p in points]
        if max(reaches) <= TOLERANCE:
            raise ValueError(f'{what}: the plane lies behind the profile that way. Tick Reverse, or use the other direction')
        tilt = math.sqrt(max(0.0, 1 - across * across)) / abs(across)
        reach = max(reaches) + abs(offset) / abs(across) + (extra + size) * tilt + 0.1 * size + 1e-4
        long = self.placed(self.blind(way * reach, draft))
        sign = 1.0 if across > 0 else -1.0
        moved = [target[i] + sign * offset * m[i] for i in range(3)]      # offset goes past the plane (positive) or stops short of it
        centre = [sum(p[i] for p in points) / len(points) + shift[i] for i in range(3)]
        return native_solid({'op': 'p1_half_space', 'solid': spec_of(long), 'origin': moved, 'normal': m, 'keep': centre})

    # ---------------------------------------------------------------- from another plane
    def from_plane(self, made, way):
        """Start on another plane: the tool is grown back past that plane (straight) and cut off by it, so the start face lies on it."""
        from mtstudio.kernel.geometry_kernel import _unit, native_solid, spec_of
        planes = [plane for plane in self.raw.get('fromPlane') or [] if isinstance(plane, dict)]
        if len(planes) != 1:
            raise ValueError('From plane: pick one plane (or face plane) to start on')
        s, sn = [float(c) for c in planes[0].get('origin') or [0.0, 0.0, 0.0]], list(_unit(planes[0]['normal'], 'fromPlane'))
        direction = [way * c for c in self.dir]
        across = _dot(direction, sn)
        if abs(across) < 1e-6:
            raise ValueError('From plane: the plane is parallel to the extrusion, so the extrusion never crosses it')
        points, size, extra = _outline(self.profile)
        begins = [_dot([s[i] - p[i] for i in range(3)], sn) / across for p in points]
        tilt = math.sqrt(max(0.0, 1 - across * across)) / abs(across)
        back = max(0.0, -min(begins)) + (extra + size) * tilt + 0.1 * size + 1e-3
        behind = self.blind(-way * back, 0.0)
        grown = native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(made), 'b': spec_of(behind)})
        centre = [sum(p[i] for p in points) / len(points) for i in range(3)]
        begin = _dot([s[i] - centre[i] for i in range(3)], sn) / across
        keep = [centre[i] + (begin + 1.0) * direction[i] for i in range(3)]      # a point on the far side of the start plane
        return native_solid({'op': 'p1_half_space', 'solid': spec_of(grown), 'origin': s, 'normal': sn, 'keep': keep})

    def from_surface(self, made, way):
        """Start on a face, flat or curved (Audit PF-042): the tool is grown back past the face and split by it; what lies beyond the face
        is kept, so the start follows the face's shape."""
        from mtstudio.kernel.geometry_kernel import _facing_of, _point, native_solid, spec_of
        near = [list(_point(point, 'fromAt')) for point in self.raw.get('fromAt') or []]
        if not near:
            raise ValueError('From surface: pick a point on the face to start from (fromAt)')
        holder = self.raw.get('fromSolid') if isinstance(self.raw.get('fromSolid'), dict) else _first_body(self.raw)
        if not holder:
            raise ValueError('From surface: pick the body that holds the face (fromSolid), or a target body')
        direction = [way * c for c in self.dir]
        back = _reach([holder], self.base, [-c for c in direction], 'From surface') if _behind(holder, self.base, direction) else 0.0
        _, size, _ = _outline(self.profile)
        behind = self.blind(-way * (back + 0.1 * size + 1e-3), 0.0)
        grown = native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(made), 'b': spec_of(behind)})
        spec = {'op': 'b7_from_face', 'solid': spec_of(grown), 'holder': spec_of(holder), 'near': near, 'direction': direction}
        facing = _facing_of(self.raw.get('fromAt'))
        if facing:
            spec['facing'] = facing
        return native_solid(spec)

    def make(self):
        from mtstudio.kernel.geometry_kernel import native_solid, spec_of
        end = _word(self.raw, 'end', ENDS, 'blind')
        end2 = _word(self.raw, 'end2', ENDS2, 'none')
        if end == 'mid plane' and end2 != 'none':
            raise ValueError('Mid plane already goes both ways: set Direction 2 to none')
        if self.start in ('plane', 'surface') and end == 'mid plane':
            raise ValueError(f'From a {self.start}: choose an end other than mid plane, and Direction 2 for the other side')
        # From a plane or a surface (Audit PF-001, round 3): each direction starts there, Direction 1 going on along the extrusion and Direction 2
        # back the other way; each side is grown past the start and cut off by it on its own, then the two are joined
        start = {'plane': self.from_plane, 'surface': self.from_surface}.get(self.start, lambda made, way: made)
        made = start(self.side(1, self.sign), self.sign)
        if end2 != 'none':
            other = start(self.side(2, -self.sign), -self.sign)
            made = native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(made), 'b': spec_of(other)})
        return made


def _first_body(raw):
    for key in ('upTo', 'targets'):
        for solid in raw.get(key) or []:
            if isinstance(solid, dict):
                return solid
    return None


def _behind(solid, start, direction):
    """Does some of the body lie behind `start` along `direction`?"""
    return min(_dot([c[i] - start[i] for i in range(3)], direction) for c in _corners([solid])) < -TOLERANCE


def op_extrude(raw):
    """Geometry.Solids.Extrude: see the module docstring. The new solid, then joined to, cut out of or intersected with the targets."""
    from mtstudio.kernel.geometry_feature_options import apply_operation, operation_of
    operation_of(raw)      # a wrong word is refused before any geometry is made
    return apply_operation(_Extrude(raw).make(), raw, 'Extrude')


def _split_by(tool, face):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from mtstudio.kernel.occ_compat import list_of_shape
    splitter, arguments, tools = BRepAlgoAPI_Splitter(), list_of_shape(), list_of_shape()
    arguments.Append(tool)
    tools.Append(face)
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    return splitter.Shape()


def _whole_plane(face, shapes):
    """The plane of a flat face, wide enough to pass through all the shapes; None for a curved face."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.occ_compat import occ_face
    surface = BRepAdaptor_Surface(occ_face(face))
    if surface.GetType() != GeomAbs_Plane:
        return None
    limits, plane = _limits([face, *shapes]), surface.Plane()
    wide = 2 * math.dist(limits[:3], limits[3:])
    plane.SetLocation(gp_Pnt(*[(limits[k] + limits[k + 3]) / 2 for k in range(3)]).Translated(_off_plane(plane, limits)))
    return BRepBuilderAPI_MakeFace(plane, -wide, wide, -wide, wide).Face()


def _off_plane(plane, limits):
    """The step from the middle of the limits square onto the plane."""
    from OCP.gp import gp_Vec
    at, n = plane.Location(), plane.Axis().Direction()
    gap = sum((a - b) * c for a, b, c in zip((at.X(), at.Y(), at.Z()), [(limits[k] + limits[k + 3]) / 2 for k in range(3)], (n.X(), n.Y(), n.Z())))
    return gp_Vec(n.X() * gap, n.Y() * gap, n.Z() * gap)


# ---------------------------------------------------------------- the build: an up-to end trims the long tool
def make_extrude_end(s):
    """The long tool of one direction trimmed at its end, as geometry_upto trims its prism, but for any tool (drafted, thin, offset):
    face  - split by the face (moved `offset` along the extrusion), the piece nearest the profile is kept (up to face, offset from surface);
    room  - the tool minus the body, the pieces that start at the profile, which run up to the first face they meet (up to next, up to body);
    runs  - the tool in common with the body, the run of material nearest the profile (a cut up to next takes only the first wall)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _bodies, _select_faces, _sketch_face, build_shape
    from mtstudio.kernel.geometry_upto import _along, _gap, _pieces, _run
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.occ_compat import list_of_shape, volume_properties
    tool, body = build_shape(s['tool']), build_shape(s['solid'])
    direction, origin, what = list(s['direction']), s['origin'], s.get('what', 'Extrude')
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*s['shift']))
    start = moved_shape(_sketch_face(s['loops'], s['profileNormal']), shift)
    from mtstudio.kernel.geometry_bodies import _limits
    limits = _limits([body])
    tolerance = max(1e-7, math.dist(limits[:3], limits[3:]) * 1e-7)

    def centre_along(shape, surface=False):
        props = GProp_GProps()
        if surface:
            BRepGProp.SurfaceProperties_s(shape, props)
        else:
            volume_properties(shape, props)
        c = props.CentreOfMass()
        return _along((c.X(), c.Y(), c.Z()), origin, direction)

    if s['mode'] == 'face':
        faces = _select_faces(body, '', s['near'], s.get('facing'))
        if len(faces) != 1:
            raise ValueError(f'{what}: the point names {len(faces)} faces; pick a point on one face to go up to')
        face = faces[0]
        if centre_along(face, True) <= 0:
            raise ValueError(f'{what}: the face lies behind the profile that way. Tick Reverse, or use the other direction')
        if s.get('offset') and s.get('offsetMode') == 'offset':     # Audit PF-041: offset along the face's own normals
            from mtstudio.kernel.geometry_part_feature_options import offset_face_along
            face = offset_face_along(face, s['offset'], direction)
        elif s.get('offset'):      # the face moved along the extrusion: past it (positive) or short of it (negative)
            move = gp_Trsf()
            move.SetTranslation(gp_Vec(*[s['offset'] * d for d in direction]))
            face = moved_shape(face, move)
        pieces = _pieces(_split_by(tool, face))
        if len(pieces) < 2:      # a flat face that does not cover the profile: its plane is carried on past its edges, as other CAD programs do (audit DM-111)
            pieces = [] if (whole := _whole_plane(face, [tool, body])) is None else _pieces(_split_by(tool, whole))
            if len(pieces) != 2 or sum(_gap(piece, start) <= tolerance for piece in pieces) != 1:
                pieces = []
        if len(pieces) < 2:
            raise ValueError(f'{what}: that face does not cut across the whole profile, so there is nothing to stop at: pick a face that covers '
                             'the profile, or use up to plane')
        nearest = min(pieces, key=centre_along)
        return _bodies(nearest, what)
    if s['mode'] == 'room':
        if s.get('offset'):     # the body moved along the extrusion: the end lies `offset` past the faces it meets (negative: short of them)
            move = gp_Trsf()
            move.SetTranslation(gp_Vec(*[s['offset'] * d for d in direction]))
            body = moved_shape(body, move)
        room = _pieces(_run(BRepAlgoAPI_Cut, tool, body, what))
        touching = [piece for piece in room if _gap(piece, start) <= tolerance]
        if not touching:
            raise ValueError(f'{what}: the profile starts inside the body, so there is no room to extrude into: move the profile out of the body, '
                             'tick Reverse, or use blind')
        reach = gp_Trsf()
        reach.SetTranslation(gp_Vec(*[c * s['reach'] for c in direction]))
        end = moved_shape(start, reach)
        if any(_gap(piece, end) <= tolerance for piece in touching):
            raise ValueError(f'{what}: some of the profile meets no face of the body that way, so there is nothing to stop at: put the profile where '
                             'the body lies ahead of all of it, tick Reverse, or use up to face or up to plane')
        made = touching[0]
        for piece in touching[1:]:
            made = _run(BRepAlgoAPI_Fuse, made, piece, what)
        return _bodies(made, what)
    runs = _pieces(_run(BRepAlgoAPI_Common, tool, body, what))
    if not runs:
        raise ValueError(f'{what}: the profile meets no material of the body that way: tick Reverse, or move the profile over the body')
    gaps = [_gap(piece, start) for piece in runs]
    nearest = min(gaps)
    made = None
    for piece, gap in zip(runs, gaps):
        if gap <= nearest + tolerance:
            made = piece if made is None else _run(BRepAlgoAPI_Fuse, made, piece, what)
    return _bodies(made, what)
