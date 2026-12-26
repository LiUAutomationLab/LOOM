"""Is a part, or an assembly, the same on both sides of a plane, and if not, where does it differ?

A symmetric shape has its centre of volume in the plane, so every plane through it in the likely directions is tried: the model axes, the principal
axes of inertia and the normals of the largest flat faces. A nearly symmetric one does not (the part on the wrong side pulls the centre along), so
the same directions are also tried through the middle of the box, the middle of the biggest body and the model origin. Points of the surface are mirrored in the plane and the distance from
each to the surface is measured: on triangles first (fast), then, where triangles cannot tell because the surface is curved, on the exact shape. A
plane where most points agree but some do not is reported as nearly symmetric, with the bodies that differ: that is the answer worth having on an
assembly whose one bracket is on the wrong side.
"""
from __future__ import annotations

import math

TOLERANCE = 1e-5      # metres
SAMPLES = 500         # mirrored points a plane is judged on
FIRST = 60            # looked at first: a plane where too few of them agree is dropped without measuring the rest
NEARLY = 0.7          # the share of points that must agree for a plane to be looked at further (and listed as tried)
NEARLY_AGREE = 0.9    # audit REV-003: "nearly symmetric" needs this share to agree ...
NEARLY_SIZE = 0.1     # ... and the part that differs no larger than this share of the model's size; else the plane is "not symmetric"
EXACT_SECONDS = 20.0  # audit REV-001: time for the exact check (the solid minus its mirror) of the planes found
EXACT_BODIES = 60     # more bodies than this: the planes are judged on the sampled points only, and the answer says so
CONFIRM = 80          # points checked on the exact shape, per plane


def _squared(p, tri):
    """Squared distance from one point to each triangle of an (n, 3, 3) array."""
    import numpy as np
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    n = np.cross(ab, ac)
    size = (n ** 2).sum(1)
    flat = size <= 1e-40
    safe = np.where(flat, 1.0, size)
    v = np.einsum('ij,ij->i', np.cross(ap, ac), n) / safe
    w = np.einsum('ij,ij->i', np.cross(ab, ap), n) / safe
    inside = (v >= 0) & (w >= 0) & (v + w <= 1) & ~flat
    best = np.where(inside, np.einsum('ij,ij->i', ap, n) ** 2 / safe, np.inf)
    for start, along in ((a, ab), (a, ac), (b, c - b)):
        length = (along ** 2).sum(1)
        t = np.clip(np.einsum('ij,ij->i', p - start, along) / np.where(length > 0, length, 1.0), 0.0, 1.0)
        best = np.minimum(best, ((p - start - t[:, None] * along) ** 2).sum(1))
    return best


def _distances(points, corners, low, high):
    """(distance to the surface, number of the nearest triangle) of each point; low and high are the triangles' boxes."""
    import numpy as np
    out, which = np.empty(len(points)), np.empty(len(points), dtype=int)
    for i, p in enumerate(points):
        bound = ((corners[:, 0] - p) ** 2).sum(1).min()      # some corner is this near, so a triangle whose box is further away cannot win
        gap = np.maximum(np.maximum(low - p, p - high), 0.0)
        near = np.nonzero((gap ** 2).sum(1) <= bound * (1 + 1e-12) + 1e-24)[0]
        squared = _squared(p, corners[near])
        best = int(squared.argmin())
        out[i], which[i] = math.sqrt(max(float(squared[best]), 0.0)), near[best]
    return out, which


def _unit(vector):
    size = math.sqrt(sum(c * c for c in vector))
    v = [c / size for c in vector]
    sign = -1 if v[max(range(3), key=lambda i: abs(v[i]))] < 0 else 1
    return [c * sign + 0.0 for c in v]


def _directions(shapes, total, limit=24):
    """The plane normals to try, each once: model axes, principal axes, then the normals of the largest flat faces."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from mtstudio.kernel.geometry_part_colours import _face_area
    from mtstudio.kernel.geometry_surface_quality import faces
    found = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    principal = total.PrincipalProperties()
    axes = [_unit([axis.X(), axis.Y(), axis.Z()]) for axis in (principal.FirstAxisOfInertia(), principal.SecondAxisOfInertia(), principal.ThirdAxisOfInertia())]
    found += axes
    # Diagonals (audit REV-002): a square, a hexagon or a cube has equal principal moments, so its principal axes are any two in that plane and its
    # diagonal planes were never tried. The bisectors of the model axes are always tried, and those of principal axes whose moments are equal.
    root = math.sqrt(0.5)
    found += [[root, root, 0.0], [root, -root, 0.0], [root, 0.0, root], [root, 0.0, -root], [0.0, root, root], [0.0, root, -root]]
    moments = principal.Moments()
    for i, j in ((0, 1), (0, 2), (1, 2)):
        a, b = moments[i], moments[j]
        if abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1e-300):
            for sign in (1, -1):
                found.append(_unit([(x + sign * y) * root for x, y in zip(axes[i], axes[j])]))
    flat = []
    for shape in shapes[:200]:
        for face in faces(shape)[:400]:
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() == GeomAbs_Plane:
                d = surface.Plane().Axis().Direction()
                flat.append((_face_area(face), _unit([d.X(), d.Y(), d.Z()])))
    found += [direction for _, direction in sorted(flat, key=lambda row: -row[0])[:60]]
    kept, same = [], math.cos(math.radians(0.02))
    for direction in found:
        if all(abs(sum(a * b for a, b in zip(direction, other))) < same for other in kept):
            kept.append(direction)
    return kept[:limit]


def _inside(corners, normals, seed, count=120):
    """Points inside the flat faces of one body: its corners alone can all land on the other side's surface by chance (a lid over a block of the same
    outline). Only flat triangles: on a curved face a point inside a triangle is not on the surface."""
    import numpy as np
    flat = np.nonzero(((normals[:, 0] * normals[:, 1]).sum(1) > 1 - 1e-9) & ((normals[:, 0] * normals[:, 2]).sum(1) > 1 - 1e-9))[0]
    area = np.linalg.norm(np.cross(corners[flat, 1] - corners[flat, 0], corners[flat, 2] - corners[flat, 0]), axis=1)
    if not len(flat) or area.sum() <= 0:
        return np.empty((0, 3))
    random = np.random.default_rng(11 + seed)
    picked, weights = corners[flat[random.choice(len(flat), count, p=area / area.sum())]], random.dirichlet((1.0, 1.0, 1.0), count)
    return (picked * weights[:, :, None]).sum(1)


def _sampled(points, whose, count):
    """Numbers of the points to mirror: a fixed shuffle (the same model gives the same answer), each body in turn so the small ones count too."""
    import numpy as np
    order = np.random.default_rng(7).permutation(len(points))
    turn, seen = np.empty(len(points), dtype=int), {}
    for place in order:
        body = int(whose[place])
        turn[place] = seen[body] = seen.get(body, -1) + 1
    return order[np.argsort(turn[order], kind='stable')][:count]


def symmetry(named, tolerance=TOLERANCE, samples=SAMPLES):
    """`named`: [(name, shape)]. {'centre_m', 'planes': [{normal, point_m, symmetric, agree, deviation_m, at_m, differs: [names]}]}, symmetric planes first."""
    import numpy as np
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh, size_of
    if not named:
        raise ValueError('There is no solid to check')
    total, corners, owner, points, whose, sag = GProp_GProps(), [], [], [], [], 0.0
    for number, (_, shape) in enumerate(named):
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, props)
        total.Add(props)
        deflection = max(size_of(shape) * 0.0015, 1e-6)
        sag = max(sag, deflection)
        mesh = analysis_mesh(shape, deflection=deflection, angular=0.3)
        p, t = np.asarray(mesh['positions'], float).reshape(-1, 3), np.asarray(mesh['indices'], int).reshape(-1, 3)
        corners.append(p[t])
        owner.append(np.full(len(t), number))
        p = np.concatenate([p, _inside(p[t], np.asarray(mesh['normals'], float).reshape(-1, 3)[t], number)])
        points.append(p)
        whose.append(np.full(len(p), number))
    corners, owner, points, whose = (np.concatenate(rows) for rows in (corners, owner, points, whose))
    low, high = corners.min(1), corners.max(1)
    middle = total.CentreOfMass()
    centre = np.array([middle.X(), middle.Y(), middle.Z()])
    chosen = _sampled(points, whose, max(samples, min(4 * len(named), 2000)))
    biggest = max(range(len(named)), key=lambda number: float(np.ptp(points[whose == number], axis=0).prod()))
    through = [centre, (points.min(0) + points.max(0)) / 2, (points[whose == biggest].min(0) + points[whose == biggest].max(0)) / 2, np.zeros(3)]
    tried = []
    for direction in _directions([shape for _, shape in named], total):
        n, offsets = np.array(direction), []
        for point in through:
            if all(abs(float((point - other) @ n)) > tolerance for other in offsets):
                offsets.append(point)
                tried.append((n, point))
    planes = []
    for n, at in tried:
        mirrored = points[chosen] - 2 * ((points[chosen] - at) @ n)[:, None] * n
        few, misses = mirrored[::max(1, len(chosen) // FIRST)], 0
        for number in range(0, len(few), 8):      # a plane that is not one is dropped after a few points
            rough, _ = _distances(few[number:number + 8], corners, low, high)
            misses += int((rough > tolerance + 2 * sag).sum())
            if misses > (1 - NEARLY) * len(few):
                break
        if misses > (1 - NEARLY) * len(few):
            continue
        distance, nearest = _distances(mirrored, corners, low, high)
        unsure = (distance > tolerance) & (distance <= 4 * sag)
        ask = np.nonzero(unsure)[0]
        ask = ask[np.argsort(-distance[ask])]
        distance[ask[CONFIRM:]] = 0.0      # the largest are measured exactly; the others are nearer still
        for i in ask[:CONFIRM]:
            distance[i] = _exact(mirrored[i], named[int(owner[nearest[i]])][1], distance[i])
        wrong = distance > tolerance
        agree = float(1 - wrong.mean())
        if agree < NEARLY:
            continue
        worst, names = int(distance.argmax()), []
        for i in sorted(np.nonzero(wrong)[0], key=lambda i: -distance[i]):
            name = named[int(whose[chosen[i]])][0]
            if name not in names:
                names.append(name)
        planes.append({'normal': [float(c) for c in n], 'point_m': [float(c) for c in centre - ((centre - at) @ n) * n], 'symmetric': not bool(wrong.any()), 'agree': agree, 'deviation_m': float(distance[worst]),
                       'at_m': [float(c) for c in points[chosen[worst]]] if wrong.any() else None, 'differs': names})
    planes.sort(key=lambda row: (not row['symmetric'], -row['agree'], row['deviation_m']))
    reach, kept = float(np.linalg.norm(points.max(0) - points.min(0))), []
    for row in planes:      # the same plane a hair aside or tilted (a principal axis of a nearly symmetric part) is said once, as the best of them
        if not any(abs(np.dot(row['normal'], other['normal'])) > math.cos(math.radians(3)) and (not row['symmetric'] and abs(np.dot(np.subtract(row['point_m'], other['point_m']), other['normal'])) < reach * 0.03)
                   for other in kept):
            kept.append(row)
    planes = kept
    exact = _confirm(named, planes, tolerance)
    for row in planes:
        row['level'] = 'symmetric' if row['symmetric'] else ('nearly' if row['agree'] >= NEARLY_AGREE and row['deviation_m'] <= NEARLY_SIZE * reach else 'not')
    order = {'symmetric': 0, 'nearly': 1, 'not': 2}
    planes.sort(key=lambda row: (order[row['level']], -row['agree'], row['deviation_m']))
    return {'centre_m': [float(c) for c in centre], 'planes': planes, 'exact': exact}


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props


def _confirm(named, planes, tolerance, seconds=EXACT_SECONDS):
    """Audit REV-001: points sampled on the surface can all miss a small feature (a 6 mm hole of a bracket had no mirror and the plane was called
    symmetric). Each plane the samples call symmetric or nearly is checked on the exact shape: every body minus the mirror of all of them. A plane is
    symmetric only when nothing is left over (under a skin `tolerance` thick, a tenth of it). Returns 'all', 'some' (time ran out) or 'none' (too many
    bodies), and marks each plane with `exact` and `differ_m3`."""
    import time
    from OCP.BRep import BRep_Builder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.Bnd import Bnd_Box
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from mtstudio.kernel.occ_compat import list_of_shape as TopTools_ListOfShape
    from OCP.TopoDS import TopoDS_Compound
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf
    if len(named) > EXACT_BODIES:
        for row in planes:
            row['exact'] = False
        return 'none'
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for _, shape in named:
        builder.Add(compound, shape)
    area = GProp_GProps()
    BRepGProp.SurfaceProperties_s(compound, area)
    limit = max(area.Mass() * tolerance * 0.1, 1e-13)
    started, done = time.monotonic(), 'all'
    for row in planes:
        if row['agree'] < NEARLY_AGREE or time.monotonic() - started > seconds:
            row['exact'] = False
            done = 'some' if row['agree'] >= NEARLY_AGREE else done
            continue
        mirror = gp_Trsf()
        mirror.SetMirror(gp_Ax2(gp_Pnt(*row['point_m']), gp_Dir(*row['normal'])))
        tools = TopTools_ListOfShape()      # the mirrored bodies as separate tools: one compound of touching solids made OCC cut nothing away
        for _, shape in named:
            tools.Append(BRepBuilderAPI_Transform(shape, mirror, True).Shape())
        left, names, box, total = [], [], Bnd_Box(), GProp_GProps()
        for name, shape in named:
            arguments = TopTools_ListOfShape()
            arguments.Append(shape)
            cut = BRepAlgoAPI_Cut()
            cut.SetArguments(arguments)
            cut.SetTools(tools)
            cut.SetFuzzyValue(max(tolerance * 0.1, 1e-7))
            cut.Build()
            if not cut.IsDone():
                continue
            props = _volume(cut.Shape())
            if props.Mass() > limit:
                names.append(name)
                total.Add(props)
                BRepBndLib.Add_s(cut.Shape(), box)
        row['exact'], row['differ_m3'] = True, float(total.Mass())
        if names:
            low, high = box.CornerMin(), box.CornerMax()
            size = max(high.X() - low.X(), high.Y() - low.Y(), high.Z() - low.Z())
            whole = sum(_volume(shape).Mass() for _, shape in named) or 1.0
            middle = total.CentreOfMass()
            row.update(symmetric=False, agree=min(row['agree'], max(0.0, 1.0 - total.Mass() / whole)), deviation_m=max(row['deviation_m'], float(size)),
                       at_m=[middle.X(), middle.Y(), middle.Z()], differs=list(dict.fromkeys([*names, *row['differs']])))
    return done


def _exact(point, shape, fallback):
    """The distance from a point to the skin of a solid (a point inside a solid is at distance 0 from the solid itself)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    vertex, shells, best = BRepBuilderAPI_MakeVertex(gp_Pnt(*[float(c) for c in point])).Vertex(), TopExp_Explorer(shape, TopAbs_SHELL), None
    while shells.More():
        measure = true_distance(vertex, shells.Current())
        if measure.IsDone():
            best = measure.Value() if best is None else min(best, measure.Value())
        shells.Next()
    return float(fallback) if best is None else best
