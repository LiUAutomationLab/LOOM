"""The mould check: wall thickness and draft of a plastic part against rules of thumb.

For every solid, each planar face is probed: a ray is sent from its centre into the material, the distance to where it leaves is the wall there. The smallest and largest wall are
compared with the band in the `plastic_rules` spec pack (default 1.0 to 4.0 mm), and a wall far outside it fails. Draft is the angle between a side face and the pull direction (the
pack's `pull`, +Z by default): a face parallel to the pull has none, one under the pack's minimum (1 degree) has too little. Planar faces, cylinders and cones whose axis is along the pull
are read; faces facing along the pull (floors and tops) need none. Undercuts: a face that opens along or against the pull whose way out is blocked by the part itself, and a hole across the pull,
need a side action. Sink risk: where the material is more than the pack's `junction_ratio` times the typical wall (a boss or rib joining a wall), the part sinks and cools slowly. It is a check of proportions a mould maker will ask about, not a mould-flow or strength analysis."""
from __future__ import annotations

import csv
import io
import math


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        yield TopoDS.Face(explorer.Current())
        explorer.Next()


def _sample_points(face, surface, grid=4):
    """Points that lie on the face itself (a face with a hole has its centre in the hole): a grid over its parameter box, kept where the classifier says inside."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN
    umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
    found = []
    for i in range(1, grid + 1):
        for j in range(1, grid + 1):
            u, v = umin + (umax - umin) * i / (grid + 1), vmin + (vmax - vmin) * j / (grid + 1)
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                point = surface.Value(u, v)
                found.append([point.X(), point.Y(), point.Z()])
    return found


def _probe(shape, face):
    """(kind, data) for a face: ('plane', normal out of the material, centre) / ('cylinder', axis) / ('cone', axis, half angle) / None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind == GeomAbs_Plane:
        direction = surface.Plane().Axis().Direction()
        normal = [direction.X(), direction.Y(), direction.Z()]
        if face.Orientation() == TopAbs_REVERSED:
            normal = [-c for c in normal]
        return 'plane', normal, _sample_points(face, surface)
    if kind == GeomAbs_Cylinder:
        d = surface.Cylinder().Axis().Direction()
        return 'cylinder', [d.X(), d.Y(), d.Z()]
    if kind == GeomAbs_Cone:
        cone = surface.Cone()
        d = cone.Axis().Direction()
        return 'cone', [d.X(), d.Y(), d.Z()], abs(cone.SemiAngle())
    return None


def _wall(shape, point, normal):
    """The distance from `point` into the material (against the outward normal) to where the ray leaves it, or None."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    try:
        finder = IntCurvesFace_ShapeIntersector()
        finder.Load(shape, 1e-6)
        finder.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*[-c for c in normal])), 1e-5, 1e3)
        hits = sorted(finder.WParameter(i) for i in range(1, finder.NbPnt() + 1) if finder.WParameter(i) > 1e-5)
    except Exception:
        return None
    return hits[0] if hits else None


def _is_wall_end(shape, point, normal, depth):
    """True when the ray from `point` along -normal runs lengthwise inside a thin wall (the rim of a shell): from its middle, the metal's edge is near on one side."""
    mid = [p - n * depth / 2 for p, n in zip(point, normal)]
    helper = [0.0, 0.0, 1.0] if abs(normal[2]) < 0.9 else [1.0, 0.0, 0.0]
    u = [normal[1] * helper[2] - normal[2] * helper[1], normal[2] * helper[0] - normal[0] * helper[2], normal[0] * helper[1] - normal[1] * helper[0]]
    length = math.sqrt(sum(c * c for c in u))
    u = [c / length for c in u]
    v = [normal[1] * u[2] - normal[2] * u[1], normal[2] * u[0] - normal[0] * u[2], normal[0] * u[1] - normal[1] * u[0]]
    for direction in (u, v, [-c for c in u], [-c for c in v]):
        reach = _wall(shape, mid, [-c for c in direction])   # _wall looks against its normal
        if reach is not None and reach < depth / 3:
            return True
    return False


def _blocked(shape, point, direction):
    """True when a ray from `point` along `direction` meets the part again (the face cannot leave the mould that way)."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    try:
        finder = IntCurvesFace_ShapeIntersector()
        finder.Load(shape, 1e-6)
        finder.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*direction)), 1e-5, 1e3)
        return any(finder.WParameter(i) > 1e-4 for i in range(1, finder.NbPnt() + 1))
    except Exception:
        return False


def mold_check(meshes):
    """CSV: part, check, status, detail: the smallest and largest wall against the band, and the faces with no draft or too little."""
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.geometry_specs import _pack
    pack = _pack('plastic_rules.json')
    pairs, _ = _shapes(meshes)
    rows = []
    for index, (mesh, shape) in enumerate(pairs):
        label = str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')
        rule = str((mesh.get('properties') or {}).get('Plastic rule') or 'default')   # Plastic > Rules > Assign plastic rule names a part's rule
        rules = {**pack['default'], **pack.get(rule, {})}
        pull = [float(c) for c in rules['pull']]
        norm = math.sqrt(sum(c * c for c in pull))
        pull = [c / norm for c in pull]
        low_wall, high_wall, minimum_draft = float(rules['wall_min']), float(rules['wall_max']), float(rules['draft_min'])
        junction, rib_ratio = float(rules.get('junction_ratio', 1.5)), float(rules.get('rib_ratio', 0.6))
        walls, none, low, undercuts, side_holes, ribs = [], [], [], 0, 0, []
        for face in _faces(shape):
            probe = _probe(shape, face)
            if probe is None:
                continue
            if probe[0] == 'plane':
                _, normal, samples = probe
                centre = samples[0] if samples else None
                along = abs(sum(a * b for a, b in zip(normal, pull)))
                draft = 90.0 - math.degrees(math.acos(min(1.0, along)))
                if abs(along) > 0.05:   # a floor or a top, or a leaning side: it must leave the mould along the pull on its own side
                    way = pull if sum(a * b for a, b in zip(normal, pull)) > 0 else [-c for c in pull]
                    if samples and any(_blocked(shape, [c + w * 1e-6 for c, w in zip(sample, way)], way) for sample in samples):
                        undercuts += 1
                for sample in samples:
                    thickness = _wall(shape, sample, normal)
                    if thickness and not _is_wall_end(shape, sample, normal, thickness):
                        walls.append((thickness * 1000, sample))
                        far = [p - n * thickness for p, n in zip(sample, normal)]
                        if (_blocked(shape, [p + n * 1e-6 for p, n in zip(sample, normal)], normal)
                                and _blocked(shape, [p - n * 1e-6 for p, n in zip(far, normal)], [-c for c in normal])):
                            ribs.append((thickness * 1000, sample))   # both faces of this slab look into the part's own cavity: a rib or a web, not a wall
            elif probe[0] == 'cylinder':
                draft = 0.0 if abs(sum(a * b for a, b in zip(probe[1], pull))) > 0.999 else 90.0
                centre = None
                if abs(sum(a * b for a, b in zip(probe[1], pull))) < 0.05:
                    side_holes += 1
            else:
                aligned = abs(sum(a * b for a, b in zip(probe[1], pull))) > 0.999
                draft = math.degrees(probe[2]) if aligned else 90.0
                centre = None
            if draft > 60.0:
                continue   # faces facing along the pull: floors and tops need no draft
            if draft < 0.05:
                none.append(centre)
            elif draft < minimum_draft - 1e-9:
                low.append(draft)
        if walls:
            smallest, largest = min(walls, key=lambda w: w[0]), max(walls, key=lambda w: w[0])
            outside = [w for w in walls if w[0] < low_wall - 1e-6 or w[0] > high_wall + 1e-6]
            status = 'fail' if smallest[0] < 0.5 * low_wall or largest[0] > 2 * high_wall else 'warn' if outside else 'ok'
            where = lambda w: 'at ' + ' '.join(f'{c * 1000:.0f}' for c in w[1])
            rows.append([label, 'wall', status, f'walls from {smallest[0]:.2f} mm ({where(smallest)}) to {largest[0]:.2f} mm ({where(largest)}); the band is {low_wall:g} to {high_wall:g} mm{f' (rule {rule})' if rule != 'default' else ''}, {len(outside)} of {len(walls)} samples outside it'])
        if undercuts or side_holes:
            parts = ([f'{undercuts} face(s) are covered by other material along the pull direction'] if undercuts else []) + ([f'{side_holes} round face(s) lie across the pull direction (a hole or boss from the side)'] if side_holes else [])
            rows.append([label, 'undercut', 'warn', '; '.join(parts) + ': they need a side action or a change of shape'])
        else:
            rows.append([label, 'undercut', 'ok', 'every face can leave the mould along the pull direction'])
        if walls:
            walls_only = [w for w in walls if all(w[0] != r[0] or w[1] != r[1] for r in ribs)]
            typical = sorted(w[0] for w in (walls_only or walls))[len(walls_only or walls) // 2]
            thick = [w for w in walls if w[0] > junction * typical + 1e-6]
            if thick:
                biggest = max(thick, key=lambda w: w[0])
                rows.append([label, 'sink', 'warn', f'{len(thick)} of {len(walls)} samples are over {junction:g} times the typical wall of {typical:.2f} mm (the most is {biggest[0]:.2f} mm at ' + ' '.join(f'{c * 1000:.0f}' for c in biggest[1]) + '): a boss or rib joining a wall sinks there'])
            else:
                rows.append([label, 'sink', 'ok', f'no sample is over {junction:g} times the typical wall of {typical:.2f} mm'])
        if ribs and walls:
            thickest = max(ribs, key=lambda r: r[0])
            ratio = thickest[0] / typical
            where = ' '.join(f'{c * 1000:.0f}' for c in thickest[1])
            if ratio > rib_ratio + 1e-6:
                rows.append([label, 'rib', 'warn', f'{len(ribs)} sample(s) lie on a slab inside the cavity (a rib or web); the thickest is {thickest[0]:.2f} mm at {where}, {ratio:.2f} times the typical wall of {typical:.2f} mm; '
                             f'a rib over {rib_ratio:g} times the wall shows as a sink mark on the far side'])
            else:
                rows.append([label, 'rib', 'ok', f'{len(ribs)} sample(s) lie on a slab inside the cavity (a rib or web); the thickest is {thickest[0]:.2f} mm, {ratio:.2f} times the typical wall of {typical:.2f} mm (at most {rib_ratio:g})'])
        if none or low:
            parts = ([f'{len(none)} face(s) parallel to the pull direction have no draft'] if none else []) + ([f'{len(low)} face(s) have under {minimum_draft:g} degrees (the least is {min(low):.2f})'] if low else [])
            rows.append([label, 'draft', 'warn', '; '.join(parts)])
        else:
            rows.append([label, 'draft', 'ok', f'every side face has at least {minimum_draft:g} degrees of draft along the pull direction {" ".join(f"{c:g}" for c in pull)}'])
    if not rows:
        raise ValueError('The model has no solids to check')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'check', 'status', 'detail'])
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')
