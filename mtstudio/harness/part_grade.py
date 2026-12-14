"""Grade a built part against a gold part, check by check, from the geometry kernel alone.

The checks are deterministic and each is reported apart, so a failure says where a model went wrong:

  * `builds`  : the model evaluates with no error and gives at least one solid;
  * `one_body`: the part's output is one connected solid (a union that did not fuse, or a cut that split the part, gives more);
  * `volume`  : within 0.5 % of the gold volume;
  * `bbox`    : every side of the bounding box within 0.5 mm of the gold one (`sides` compares the sizes along x, y and z;
                `placed` also compares where the box is, for descriptions that fix the origin);
  * `holes`   : the round holes (full concave cylinders, through or blind) are the gold ones: same count, and when the description fixes
                the origin, each gold hole has a built one of its diameter on its axis line (parallel, within 0.5 mm). Counting alone let
                a hole drilled top to bottom pass for one that runs front to back (create bench 2026-12-07, task 1.1);
  * `shape`   : the material in one part and not the other (built minus gold plus gold minus built) is within 0.5 % of the gold
                volume. A solid block the size of an L-bracket has the bracket's box; this does not pass it. When the agent chose the
                frame (a loose description, a drawing), the part is first turned and moved onto the gold one the best of 24 ways.

    python -m mtstudio.harness.part_grade "User Library/PracticeProblems/Level01_BasicSketch/PP1_01.mt"
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

VOLUME_TOLERANCE = 0.005   # 0.5 %
BOX_TOLERANCE = 0.0005     # 0.5 mm, in metres
CHECKS = ('builds', 'one_body', 'volume', 'bbox', 'holes', 'shape')
HOLE_TOLERANCE = 0.5       # mm: a hole's axis line off the gold one, and its diameter off by 0.05 mm
SHAPE_TOLERANCE = 0.005    # the misfit volume, as a share of the gold volume


def _output_shapes(result: dict) -> list:
    """The shapes of the solids the model gives as outputs (an intermediate feature is not part of the part)."""
    from mtstudio.kernel.geometry_export import _shapes
    meshes = (result.get('wireframe') or {}).get('meshes', [])
    shapes, _ = _shapes(meshes)
    return [shape for _, shape in shapes]


def _solids(shapes: list) -> list:
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    found = []
    for shape in shapes:
        explorer = TopExp_Explorer(shape, TopAbs_SOLID)
        while explorer.More():
            found.append(explorer.Current())
            explorer.Next()
    return found


def _volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    return props.Mass()


def _box(shapes: list) -> list[float]:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    for shape in shapes:
        BRepBndLib.AddOptimal_s(shape, box, False, False)
    low, high = box.CornerMin(), box.CornerMax()
    return [low.X(), low.Y(), low.Z(), high.X(), high.Y(), high.Z()]


def round_holes(solid) -> list[dict]:
    """Full concave cylinders in the solid: one per hole, however many faces the kernel split it into."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    groups: dict = {}
    explorer = TopExp_Explorer(solid, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        explorer.Next()
        surface = BRepAdaptor_Surface(face, True)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cylinder = surface.Cylinder()
        u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
        props = BRepLProp_SLProps(surface, (u0 + u1) / 2, (v0 + v1) / 2, 1, 1e-9)
        if not props.IsNormalDefined():
            continue
        normal = props.Normal()
        if face.Orientation() == TopAbs_REVERSED:
            normal.Reverse()
        point, axis = props.Value(), cylinder.Axis()
        location, direction = axis.Location(), axis.Direction()
        # the radial direction from the axis to the point: a hole's material normal points toward the axis
        dx, dy, dz = point.X() - location.X(), point.Y() - location.Y(), point.Z() - location.Z()
        along = dx * direction.X() + dy * direction.Y() + dz * direction.Z()
        rx, ry, rz = dx - along * direction.X(), dy - along * direction.Y(), dz - along * direction.Z()
        if rx * normal.X() + ry * normal.Y() + rz * normal.Z() >= 0:
            continue   # convex: a boss or a rounded end, not a hole
        # one key per axis line and radius: the axis point nearest the origin, the direction made sign-free
        d = (direction.X(), direction.Y(), direction.Z())
        if max(d, key=abs) < 0:
            d = tuple(-c for c in d)
        t = location.X() * d[0] + location.Y() * d[1] + location.Z() * d[2]
        foot = (location.X() - t * d[0], location.Y() - t * d[1], location.Z() - t * d[2])
        key = (tuple(round(c * 1e5) for c in foot), tuple(round(c, 3) for c in d), round(cylinder.Radius() * 1e5))
        groups.setdefault(key, []).append(abs(u1 - u0))
    holes = []
    for (foot, direction, radius), spans in groups.items():
        if sum(spans) >= 2 * math.pi - 1e-3:   # a full circle round the axis: a hole, not a concave round between two faces
            holes.append({'diameter_mm': round(2 * radius / 100, 3), 'axis': direction, 'at_mm': tuple(round(c / 100, 2) for c in foot)})
    return holes


def measure(root, source_path: str, source: str | None = None) -> dict:
    """Build the model and measure what the checks need. Never raises: a model that does not build says so."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        result = evaluate_library_workspace(Path(root), {'source_path': source_path, **({'source': source} if source is not None else {})})
        shapes = _output_shapes(result)
        measured = _measure_shapes(shapes, result)
    except Exception as error:   # noqa: BLE001  (a broken model is a result, not a crash of the bench)
        return {'builds': False, 'error': f'{type(error).__name__}: {error}'[:400], 'warnings': []}
    return measured


def solids_of(root, source_path: str, source: str | None = None) -> list:
    """The solids a model gives as outputs, built; [] when it does not build. Without a source, the file's own text."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        return _solids(_output_shapes(evaluate_library_workspace(Path(root), {'source_path': source_path, **({'source': source} if source is not None else {})})))
    except Exception:            # noqa: BLE001
        return []


def _compound(solids: list):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for solid in solids:
        builder.Add(out, solid)
    return out


def misfit(built: list, gold: list) -> dict | None:
    """The material in one part and not the other, in mm3: built minus gold (extra) and gold minus built (missing). Both parts in the
    same frame, as a description that fixes the origin puts them. None when the kernel cannot cut them."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    if not built or not gold:
        return None
    a, b = _compound(built), _compound(gold)
    out = {}
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape
    for key, (one, other) in (('extra_mm3', (a, b)), ('missing_mm3', (b, a))):
        # fuzzy: two separately built parts share faces that match only to rounding (part 1.3's bores: a plain cut of the part from a copy
        # of itself found no overlap at all and called the whole volume extra)
        cut, arguments, cutters = BRepAlgoAPI_Cut(), list_of_shape(), list_of_shape()
        arguments.Append(one)
        cutters.Append(other)
        cut.SetArguments(arguments)
        cut.SetTools(cutters)
        tune(cut, fuzzy=1e-6)
        cut.Build()
        if not cut.IsDone():
            return None
        out[key] = round(sum(_volume(solid) for solid in _solids([cut.Shape()])) * 1e9, 2)
    return out


def _turns() -> list[tuple]:
    """The 24 ways to turn a part so its faces stay on the axes (rotation matrices of signed axis permutations, determinant +1)."""
    from itertools import permutations, product
    out = []
    for order in permutations(range(3)):
        for signs in product((1, -1), repeat=3):
            rows = [[signs[i] if j == order[i] else 0 for j in range(3)] for i in range(3)]
            det = (rows[0][0] * (rows[1][1] * rows[2][2] - rows[1][2] * rows[2][1]) - rows[0][1] * (rows[1][0] * rows[2][2] - rows[1][2] * rows[2][0])
                   + rows[0][2] * (rows[1][0] * rows[2][1] - rows[1][1] * rows[2][0]))
            if det == 1:
                out.append(tuple(tuple(row) for row in rows))
    return out


def aligned_misfit(built: list, gold: list) -> dict | None:
    """misfit() when the agent chose its own frame (a loose description, a drawing): the built part turned each of the 24 ways whose box
    sides match the gold's (within 1 mm), moved so the boxes' low corners meet, and the best fit kept. 'turn' says which won."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf
    if not built or not gold:
        return None
    if len(built) == len(gold) and all(any(one.IsPartner(other) for other in gold) for one in built):
        # the very same shapes (a reference graded against itself): a turned copy of a shape cut from that shape found no overlap (1.3)
        return {**misfit(built, gold), 'turn': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}
    gold_box = _box(gold)
    want = [gold_box[i + 3] - gold_box[i] for i in range(3)]
    best = None
    for turn in _turns():
        trsf = gp_Trsf()
        trsf.SetValues(*turn[0], 0.0, *turn[1], 0.0, *turn[2], 0.0)
        turned = [BRepBuilderAPI_Transform(solid, trsf, False).Shape() for solid in built]   # a located shape, not a geometry copy: a copied 1.3 crank did not overlap itself in a cut
        box = _box(turned)
        if any(abs((box[i + 3] - box[i]) - want[i]) > 0.001 for i in range(3)):
            continue
        move = gp_Trsf()
        from OCP.gp import gp_Vec
        move.SetTranslation(gp_Vec(gold_box[0] - box[0], gold_box[1] - box[1], gold_box[2] - box[2]))
        placed = [BRepBuilderAPI_Transform(solid, move, False).Shape() for solid in turned]
        fit = misfit(_solids(placed), gold)
        if fit is not None and (best is None or fit['extra_mm3'] + fit['missing_mm3'] < best['extra_mm3'] + best['missing_mm3']):
            best = {**fit, 'turn': [list(row) for row in turn]}
    return best


def _parallel(a, b) -> bool:
    return abs(abs(sum(x * y for x, y in zip(a, b))) - 1) < 1e-3


def _line_gap(hole: dict, other: dict) -> float:
    """How far `other`'s axis line passes from `hole`'s, in mm, for parallel axes (at_mm is each line's point nearest the origin)."""
    d = hole['axis']
    diff = [p - q for p, q in zip(other['at_mm'], hole['at_mm'])]
    along = sum(x * y for x, y in zip(diff, d))
    return math.sqrt(max(sum(x * x for x in diff) - along * along, 0.0))


def match_holes(built: list[dict], gold: list[dict]) -> dict:
    """Each gold hole paired with a built one of its diameter on its axis line; what is left over on either side."""
    left, missing = list(built), []
    for hole in gold:
        found = next((h for h in left if abs(h['diameter_mm'] - hole['diameter_mm']) <= 0.05 and _parallel(h['axis'], hole['axis'])
                      and _line_gap(hole, h) <= HOLE_TOLERANCE), None)
        if found is None:
            missing.append(hole)
        else:
            left.remove(found)
    return {'missing': missing, 'extra': left}


def nearest(fixed: list, moving: list) -> dict | None:
    """How far the solids `moving` are from the solids `fixed`, between their closest points (not their boxes: a ball above a dome
    has boxes that overlap and still does not touch it): {'gap_mm', 'move_mm': the (x, y, z) that takes the moving nearest point onto
    the fixed one}. None when it cannot be measured."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopoDS import TopoDS_Compound

    def compound(solids):
        out, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(out)
        for solid in solids:
            builder.Add(out, solid)
        return out
    if not fixed or not moving:
        return None
    distance = BRepExtrema_DistShapeShape(compound(fixed), compound(moving))
    if not distance.IsDone() or distance.NbSolution() < 1:
        return None
    to, start = distance.PointOnShape1(1), distance.PointOnShape2(1)
    return {'gap_mm': distance.Value() * 1000,
            'move_mm': [(to.X() - start.X()) * 1000, (to.Y() - start.Y()) * 1000, (to.Z() - start.Z()) * 1000]}


def _measure_shapes(shapes: list, result: dict) -> dict:
    warnings = [str(w) for w in result.get('warnings', [])]
    errors = [w for w in warnings if 'error' in w.lower() or w.startswith('Not built')]
    solids = _solids(shapes)
    if not solids or errors:   # valid means every module built: a part whose last feature failed is not the part, even if earlier solids show
        return {'builds': False, 'error': '; '.join(errors[:3]) or '; '.join(warnings[:3]) or 'no solid among the model outputs', 'warnings': warnings}
    box = _box(shapes)
    return {'builds': True, 'warnings': warnings, 'outputs': len(shapes), 'bodies': len(solids),
            'volume_mm3': round(sum(_volume(solid) for solid in solids) * 1e9, 2),
            'box_mm': [round(value * 1000, 3) for value in box],
            'holes': sorted((hole for solid in solids for hole in round_holes(solid)), key=lambda h: (h['diameter_mm'], h['at_mm']))}


# -- the evaluator: the same measurements, for a brief and for an agent's draft_measure ------------------------------------------
def _part_shape(context):
    from mtstudio.harness.evaluators import NotApplicable, measurement
    meshes, warnings = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to measure.')
    try:
        from mtstudio.kernel.geometry_export import _shapes
    except ImportError as error:
        from mtstudio.harness.evaluators import Unavailable
        raise Unavailable(f'Open CASCADE is not available in this Python: {error}') from error
    shapes = [shape for _, shape in _shapes(meshes)[0]]
    measured = _measure_shapes(shapes, {'warnings': warnings})
    if not measured['builds']:
        raise NotApplicable(f"The model does not build cleanly: {measured['error'][:200]}")
    long, mid, short = sorted(sides(measured['box_mm']), reverse=True)
    holes = measured['holes']
    listed = ', '.join(f"{hole['diameter_mm']:g} mm" for hole in holes[:12])
    return [measurement('bodies', measured['bodies'], 'count', note='Separate solids in the outputs: a finished part is one.'),
            measurement('holes', len(holes), 'count', note=f'Round holes (full concave cylinders): {listed}' if holes else 'No round holes.'),
            measurement('size_long', long / 1000, 'm'), measurement('size_mid', mid / 1000, 'm'), measurement('size_short', short / 1000, 'm')]


def register_evaluator():
    from mtstudio.harness.evaluators import REGISTRY, Evaluator, Output, register
    if 'part.shape' in REGISTRY:
        return
    register(Evaluator('part.shape', 'Part shape', 'How many separate bodies and round holes the part has, and its bounding box sides from longest to shortest (whichever axis they lie on).',
                       (Output('bodies', 'count', 'number', 'Separate solids'), Output('holes', 'count', 'number', 'Round holes, through or blind'),
                        Output('size_long', 'm', 'number', 'Longest side of the bounding box'), Output('size_mid', 'm', 'number', 'Middle side of the bounding box'),
                        Output('size_short', 'm', 'number', 'Shortest side of the bounding box')),
                       _part_shape, requires=('model', 'solids'), fidelity=2, cost={'seconds': 2.0, 'money': 0.0}))


def sides(box: list[float]) -> list[float]:
    return [round(box[i + 3] - box[i], 3) for i in range(3)]


def grade(measured: dict, gold: dict, *, placed: bool = True, any_axis: bool = False, fit: dict | None = None) -> dict:
    """{check: {'pass': bool, 'got': .., 'want': ..}} for every check. A check after a failed build fails with nothing measured.
    `fit` is misfit() of the built part against the gold one (aligned_misfit() when the agent chose the frame); the shape check is made
    whenever `fit` is given, and fails when the part could not be lined up with the gold one at all (`fit` = {} : no turn matches its box)."""
    out = {'builds': {'pass': bool(measured.get('builds')), 'got': measured.get('error', '') or 'builds', 'want': 'builds'}}
    if not measured.get('builds'):
        for check in CHECKS[1:]:
            out[check] = {'pass': False, 'got': None, 'want': None}
        return out
    out['one_body'] = {'pass': measured['bodies'] == 1, 'got': measured['bodies'], 'want': 1}
    error = abs(measured['volume_mm3'] - gold['volume_mm3']) / gold['volume_mm3']
    out['volume'] = {'pass': error <= VOLUME_TOLERANCE, 'got': measured['volume_mm3'], 'want': gold['volume_mm3'], 'error_pct': round(100 * error, 3)}
    got, want = sides(measured['box_mm']), sides(gold['box_mm'])
    if any_axis:   # a loose description may leave which way is up to the agent: compare the sizes, not their axes
        got, want = sorted(got), sorted(want)
    worst = max(abs(a - b) for a, b in zip(got, want))
    if placed and not any_axis:
        worst = max(worst, *(abs(a - b) for a, b in zip(measured['box_mm'], gold['box_mm'])))
    out['bbox'] = {'pass': worst <= BOX_TOLERANCE * 1000, 'got': got, 'want': want, 'worst_mm': round(worst, 3), 'placed': placed and not any_axis}
    holes = {'pass': len(measured['holes']) == len(gold['holes']), 'got': len(measured['holes']), 'want': len(gold['holes'])}
    if placed and not any_axis:
        paired = match_holes(measured['holes'], gold['holes'])
        holes.update(missing=paired['missing'], extra=paired['extra'])
        holes['pass'] = holes['pass'] and not paired['missing'] and not paired['extra']
    else:   # the frame is the agent's: compare the diameters, not where the holes are
        holes['pass'] = holes['pass'] and sorted(h['diameter_mm'] for h in measured['holes']) == sorted(h['diameter_mm'] for h in gold['holes'])
    out['holes'] = holes
    if fit == {}:
        out['shape'] = {'pass': False, 'got': None, 'want': 'a part that lines up with the reference', 'error_pct': None}
    elif fit is not None:
        wrong = fit['extra_mm3'] + fit['missing_mm3']
        out['shape'] = {'pass': wrong <= SHAPE_TOLERANCE * gold['volume_mm3'], 'got': fit, 'want': f"under {SHAPE_TOLERANCE * gold['volume_mm3']:.0f} mm3 misplaced",
                        'error_pct': round(100 * wrong / gold['volume_mm3'], 2)}
    return out


def main(argv=None) -> int:
    import json
    root = Path(__file__).resolve().parents[2] / 'model_library'
    for path in (argv if argv is not None else sys.argv[1:]):
        print(path, json.dumps(measure(root, path), indent=1))
    return 0


register_evaluator()


if __name__ == '__main__':
    raise SystemExit(main())
