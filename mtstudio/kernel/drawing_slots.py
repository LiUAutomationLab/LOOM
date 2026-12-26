"""Slots on a drawing: one callout (width x length over all, THRU or depth) and the place of the centre, however the slot was modelled.

A slot cut as a box and two cylinders, or as a sketch with two arcs, used to be read tool by tool: four coordinates for its sides and ends and two "holes"
(office chair, 2026-12-23: "4X Ø8.5 THRU" on two slots). It is found in the finished solid instead: two equal half cylinders that face each other, with flat
sides between them. Slots along a principal axis are read; one at an angle keeps the dimensions of its tools.
"""
from __future__ import annotations

import math

TOL = 1e-6      # m


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    while walk.More():
        yield occ_face(walk.Current())
        walk.Next()


def _half_cylinders(shape):
    """[(axis index, radius, centre with 0 along the axis, direction its middle faces, lo, hi)] of the concave half cylinders along a principal axis."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.drawing_features import axis_of
    pieces = {}
    for face in _faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cylinder = surface.Cylinder()
        d, at = cylinder.Axis().Direction(), cylinder.Location()
        name = axis_of((d.X(), d.Y(), d.Z()))
        if name is None:
            continue
        k = 'xyz'.index(name)
        foot = [at.X(), at.Y(), at.Z()]
        u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
        point, normal = gp_Pnt(), gp_Vec()
        BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, point, normal)
        out = [point.X() - foot[0], point.Y() - foot[1], point.Z() - foot[2]]
        out[k] = 0.0
        if normal.X() * out[0] + normal.Y() * out[1] + normal.Z() * out[2] >= 0:      # a round outside, not a hole
            continue
        ends = [foot[k] + (d.X(), d.Y(), d.Z())[k] * v for v in (v0, v1)]
        foot[k] = 0.0
        key = (k, round(cylinder.Radius(), 7), tuple(round(c, 7) + 0.0 for c in foot))
        row = pieces.setdefault(key, {'span': 0.0, 'middle': [0.0, 0.0, 0.0], 'lo': math.inf, 'hi': -math.inf})
        row['span'] += abs(u1 - u0)
        weight = math.sin(min(abs(u1 - u0), math.pi) / 2)      # a half made of two quarters faces the way they face together
        row['middle'] = [m + weight * o for m, o in zip(row['middle'], out)]
        row['lo'], row['hi'] = min(row['lo'], *ends), max(row['hi'], *ends)
    found = []
    for (k, radius, foot), row in pieces.items():
        length = math.hypot(*row['middle'])
        if abs(row['span'] - math.pi) < 1e-3 and length > 0:
            found.append((k, radius, foot, tuple(c / length for c in row['middle']), row['lo'], row['hi']))
    return found


def slots_of(shape):
    """The slots of a finished solid: [{'axis', 'along' (index), 'radius', 'length' (over all), 'ends' (the two end centres), 'start', 'end', 'through', 'depth'}]."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN
    halves, slots, used = _half_cylinders(shape), [], set()
    if len(halves) < 2:
        return []
    classifier = BRepClass3d_SolidClassifier(shape)

    def solid(point):
        classifier.Perform(gp_Pnt(*point), 1e-7)
        return classifier.State() == TopAbs_IN
    pairs = []
    for i, a in enumerate(halves):
        for j in range(i + 1, len(halves)):
            b = halves[j]
            gap = [q - p for p, q in zip(a[2], b[2])]
            far = math.hypot(*gap)
            if a[0] != b[0] or abs(a[1] - b[1]) > TOL or abs(a[4] - b[4]) > 1e-5 or abs(a[5] - b[5]) > 1e-5 or far < TOL:
                continue
            u = [c / far for c in gap]
            if max(abs(c) for c in u) < 1 - 1e-6:      # at an angle
                continue
            if sum(p * q for p, q in zip(a[3], u)) < -1 + 1e-3 and sum(p * q for p, q in zip(b[3], u)) > 1 - 1e-3:
                pairs.append((far, i, j, u))
    for far, i, j, u in sorted(pairs, key=lambda row: row[0]):      # the nearest pair first: two slots in one line are not one long slot
        if i in used or j in used:
            continue
        (k, radius, foot, _, lo, hi), other = halves[i], halves[j][2]
        along = 'xyz'.index('xyz'[max(range(3), key=lambda n: abs(u[n]))])
        side = 3 - k - along
        middle = [(p + q) / 2 for p, q in zip(foot, other)]
        middle[k] = (lo + hi) / 2

        def at(offset=0.0, height=None):
            point = list(middle)
            point[side] += offset
            if height is not None:
                point[k] = height
            return point
        skin = 2e-5
        if solid(at()) or solid(at(radius - skin)) or solid(at(skin - radius)) or not solid(at(radius + skin)) or not solid(at(-radius - skin)):
            continue      # nothing cut between them, or no flat sides there
        low, high = solid(at(height=lo - skin)), solid(at(height=hi + skin))
        if low and high:
            continue
        used |= {i, j}
        entry, bottom = (hi, lo) if low else (lo, hi)
        axis = [0.0, 0.0, 0.0]
        axis[k] = 1.0 if bottom > entry else -1.0
        ends = []
        for centre in (foot, other):
            centre = list(centre)
            centre[k] = entry
            ends.append(tuple(centre))
        slots.append({'axis': tuple(axis), 'along': along, 'radius': radius, 'length': far + 2 * radius, 'ends': ends, 'start': tuple(at(height=entry)),
                      'end': tuple(at(height=bottom)), 'through': not (low or high), 'depth': hi - lo if low or high else None})
    return slots


def _within(slot, point, extra=2e-6):
    """Whether a point lies in the outline of the slot, seen along its axis."""
    k, along = max(range(3), key=lambda n: abs(slot['axis'][n])), slot['along']
    side = 3 - k - along
    return abs(point[along] - slot['start'][along]) <= slot['length'] / 2 + extra and abs(point[side] - slot['start'][side]) <= slot['radius'] + extra


def _at_an_end(slot, centre, axis, radius):
    k = max(range(3), key=lambda n: abs(slot['axis'][n]))
    return radius is not None and abs(radius - slot['radius']) <= 2e-6 and abs(axis[k]) > 1 - 1e-6 and \
        any(all(abs(centre[n] - end[n]) <= 2e-6 for n in range(3) if n != k) for end in slot['ends'])


def _flat_faces(shape, slots):
    """{(axis name, coordinate): a point} of the flat faces that are not the side of a slot."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.drawing_features import _plane_of, axis_of
    found = {}
    for face in _faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        normal, origin = _plane_of(surface)
        name = axis_of(normal)
        if name is None:
            continue
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        centre = props.CentreOfMass()
        point = (centre.X(), centre.Y(), centre.Z())
        n = 'xyz'.index(name)
        if not any(n == 3 - slot['along'] - max(range(3), key=lambda m: abs(slot['axis'][m])) and _within(slot, point) for slot in slots):
            found.setdefault((name, round(origin[n], 6)), point)
    return found


def read_slots(features, shape):
    """The features of one solid with its slots read as slots: the holes, sides and arcs of the tools that made them give way to one hole feature each."""
    slots = slots_of(shape)
    if not slots:
        return features
    from mtstudio.kernel.drawing_features import _feature, _mm
    flat, kept, texts = _flat_faces(shape, slots), [], {}
    for feature in features:
        if feature['kind'] == 'hole':
            mine = next((n for n, slot in enumerate(slots) if _at_an_end(slot, feature['start'], feature['axis'], feature.get('radius'))
                         or (feature.get('radius') and abs(feature['radius'] - slot['radius']) <= 2e-6 and _within(slot, feature['start'])
                             and abs(sum(p * q for p, q in zip(feature['axis'], slot['axis']))) > 1 - 1e-6)), None)
            if mine is None:
                kept.append(feature)
            elif ', ' in str(feature.get('callout') or ''):      # a slot of the hole wizard with a counterbore or countersink
                texts[mine] = feature['callout'].partition(', ')[2]
            continue
        before = len(feature['coords']) + len(feature['arcs'])
        coords = []
        for item in feature['coords']:
            n = 'xyz'.index(item['axis'])
            cut = next((slot for slot in slots if _within(slot, item['point']) and abs(slot['axis'][n]) < 0.5 and (
                abs(abs(item['value'] - slot['start'][n]) - (slot['length'] / 2 if n == slot['along'] else slot['radius'])) <= 2e-6
                or any(abs(item['value'] - end[n]) <= 2e-6 for end in slot['ends']))), None)
            if cut is None:
                coords.append(item)
            elif (item['axis'], round(item['value'], 6)) in flat:      # another face lies there too: the size is that face's
                coords.append({'axis': item['axis'], 'value': item['value'], 'point': flat[item['axis'], round(item['value'], 6)]})
        arcs = [arc for arc in feature['arcs'] if not any(_at_an_end(slot, arc['centre'], arc['axis'], arc['radius']) for slot in slots)]
        if feature['kind'] == 'pocket' and before and not arcs and not feature['holes'] and not feature['circles'] and \
                all(any(abs(slot['axis']['xyz'.index(item['axis'])]) > 0.5 for slot in slots) for item in coords):
            continue      # the tool that cut the slot: nothing of it is left but its height
        feature['coords'], feature['arcs'] = coords, arcs
        kept.append(feature)
    number = sum(1 for feature in kept if feature['kind'] == 'hole')
    for n, slot in enumerate(slots):
        text = f'{_mm(2 * slot["radius"])} x {_mm(slot["length"])} SLOT' + (f', {texts[n]}' if n in texts else '')
        kept.append(_feature('hole', f'hole {number + n + 1}', start=slot['start'], end=slot['end'], radius=slot['radius'], axis=slot['axis'], spec={'op': 'slot'},
                             through=slot['through'], depth=slot['depth'], callout=text, ends=slot['ends']))
    return kept
