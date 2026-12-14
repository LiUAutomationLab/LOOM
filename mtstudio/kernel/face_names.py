"""Face names that survive rebuilds (MT_DRAWINGS.md section 5.3).

A reference to "the bottom face of the base" must find that face again after the model changes. Each face of a solid is
named `<part>.<role>` from what it *is*, not from its place in a list the kernel happens to produce:

- a plane facing along an axis is `top` / `bottom` (z), `front` / `back` (y), `left` / `right` (x); when a part has
  several, the one furthest out is `top`, the next `top.2`, and so on (so a pocket floor is `top.2`, whatever its depth);
- a plane that faces no axis is `slope.N`;
- a cylinder is a `bore.N` when it is a full hole, a `boss.N` when it is a full convex cylinder, `fillet.N` / `round.N`
  when it is a part of one (concave / convex);
- cones, spheres and tori are `cone.N`, `sphere.N`, `torus.N`; anything else is `face.N`.

N counts in a fixed order (axis, size, position), so changing a hole's diameter keeps its name, and moving one hole
past another is the only way to swap two. Where a name no longer exists, a reference can still carry the way picks do
(a point on the face and its direction): `resolve` tries the name first and then the nearest face with that direction,
and says which it used, so the checker can report a reference that no longer lands on a face.

This is kernel infrastructure: Sketch (projected edges), Press-pull and Optimise can use the same names."""
import math

from mtstudio.kernel.drawing_features import TOL, axis_of

ROLES = {('z', 1): 'top', ('z', -1): 'bottom', ('y', -1): 'front', ('y', 1): 'back', ('x', -1): 'left', ('x', 1): 'right'}


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        yield occ_face(explorer.Current())
        explorer.Next()


def _describe(face):
    """What a face is: {'kind', 'normal'|'axis', 'point', 'area', ...} in model metres."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp, BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt, gp_Vec
    surface = BRepAdaptor_Surface(face)
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    centre = props.CentreOfMass()
    point = (centre.X(), centre.Y(), centre.Z())
    kind = surface.GetType()
    info = {'point': point, 'area': props.Mass(), 'face': face}
    u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    probe, vec = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, probe, vec)
    outward = (vec.X(), vec.Y(), vec.Z())
    length = math.sqrt(sum(c * c for c in outward)) or 1.0
    outward = tuple(c / length for c in outward)
    if kind == GeomAbs_Plane:
        info.update(kind='plane', normal=outward)
    elif kind == GeomAbs_Cylinder:
        cyl = surface.Cylinder()
        d = cyl.Axis().Direction()
        axis = (d.X(), d.Y(), d.Z())
        loc = cyl.Location()
        o = (loc.X(), loc.Y(), loc.Z())
        along = sum(a * b for a, b in zip(o, axis))
        foot = tuple(c - along * u for c, u in zip(o, axis))
        radial = tuple(p - (sum(a * b for a, b in zip(point, axis))) * u - f for p, u, f in zip(point, axis, foot))
        # the normal from the face's own parameters points outward from the material; concave when it points at the axis
        probe_radial = tuple(p - (sum(a * b for a, b in zip((probe.X(), probe.Y(), probe.Z()), axis))) * u - f
                             for p, u, f in zip((probe.X(), probe.Y(), probe.Z()), axis, foot))
        concave = sum(a * b for a, b in zip(outward, probe_radial)) < 0
        info.update(kind='cylinder', axis=axis, radius=cyl.Radius(), foot=foot, concave=concave, full=abs(u1 - u0) >= 2 * math.pi - 1e-6)
    elif kind == GeomAbs_Cone:
        info.update(kind='cone', axis=(0.0, 0.0, 1.0))
    elif kind == GeomAbs_Sphere:
        info.update(kind='sphere')
    elif kind == GeomAbs_Torus:
        info.update(kind='torus')
    else:
        info.update(kind='other')
    if face.Orientation() == TopAbs_REVERSED and info['kind'] == 'plane':
        pass                                   # BRepGProp_Face.Normal already accounts for the orientation
    return info


def name_faces(shape, label='part'):
    """The named faces of a solid: [{'name', 'kind', 'point', 'area', ...}], in a fixed order. `label` is the part's name."""
    described = [_describe(face) for face in _faces(shape)]
    groups = {}
    for info in described:
        if info['kind'] == 'plane':
            axis = axis_of(info['normal'])
            if axis is None:
                key = ('slope',)
                info['order'] = (tuple(round(c, 4) for c in info['normal']), round(sum(a * b for a, b in zip(info['point'], info['normal'])), 7))
            else:
                sign = 1 if info['normal']['xyz'.index(axis)] > 0 else -1
                key = (ROLES[(axis, sign)],)
                info['order'] = (-sign * info['point']['xyz'.index(axis)],)
        elif info['kind'] == 'cylinder':
            axis = axis_of(info['axis'])
            role = ('bore' if info['concave'] else 'boss') if info['full'] else ('fillet' if info['concave'] else 'round')
            key = (role,)
            info['order'] = (axis or '', round(info['radius'], 7), tuple(round(c, 6) for c in info['foot']), round(info['point']['xyz'.index(axis)], 6) if axis else 0)
        else:
            key = (info['kind'] if info['kind'] != 'other' else 'face',)
            info['order'] = tuple(round(c, 6) for c in info['point'])
        groups.setdefault(key[0], []).append(info)
    named = []
    for role, members in groups.items():
        members.sort(key=lambda m: (m['order'], -m['area']))
        for number, info in enumerate(members, 1):
            suffix = '' if number == 1 and role in ROLES.values() else f'.{number}'
            info['name'] = f'{label}.{role}{suffix}'
            named.append(info)
    return sorted(named, key=lambda i: i['name'])


def reference_of(info):
    """The fallback a reference carries: the name, a point on the face and its direction."""
    direction = info.get('normal') or info.get('axis') or (0.0, 0.0, 0.0)
    return {'name': info['name'], 'point': tuple(info['point']), 'direction': tuple(direction)}


def resolve(named, reference):
    """Find a reference among `named` faces: by name ('named'), else the nearest face with the same kind of direction
    ('fallback'), else None ('lost'). Returns (info or None, status)."""
    for info in named:
        if info['name'] == reference.get('name'):
            return info, 'named'
    point, direction = reference.get('point'), reference.get('direction')
    if point is None or direction is None:
        return None, 'lost'
    best = None
    for info in named:
        face_direction = info.get('normal') or info.get('axis')
        if face_direction is None:
            continue
        dot = sum(a * b for a, b in zip(face_direction, direction))
        if (abs(dot) if info.get('normal') is None else dot) < 1 - 1e-4:      # a plane faces one way; a cylinder's axis has no sign
            continue
        distance = math.dist(info['point'], point)
        if best is None or distance < best[0]:
            best = (distance, info)
    return (best[1], 'fallback') if best else (None, 'lost')


def plane_coordinate(info):
    """(axis, value) of an axis-aligned plane, else None."""
    if info.get('kind') != 'plane':
        return None
    axis = axis_of(info['normal'])
    return None if axis is None else (axis, info['point']['xyz'.index(axis)])
