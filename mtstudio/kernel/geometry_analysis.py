"""Mass properties and interference/clearance checks for an evaluated model.

Works on the exact shapes rebuilt from build specs. Every part is compared with
every other, inside a sub-assembly too; only the bodies of one and the same part
are left out (mesh_origin.mark_parts says which part a body is of), and the report
says how many pairs that were. Parts marked Reference only are not counted.
"""
import time

TOLERANCE_VOLUME = 1e-9      # m3 (1 mm3): an overlap smaller than this counts only when the two skins really cross
LEAST_VOLUME = 1e-12         # m3 (0.001 mm3): less than this is numerical noise (geometry_contact.OVERLAP_VOLUME)
SKIN = 1e-5                  # m: a mesh point this near the other part's skin is on it (two copies turned about an axis meet to 0.0004 mm, not exactly)
MAX_CANDIDATES = 6000


def _group(mesh):
    return str(mesh.get('output_port', '')).split('[')[0]


def _together(a, b, ignore_same_group):
    """Whether a pair is left out: None (the default) the bodies of one part, True every pair of one output, False none."""
    if ignore_same_group is None:
        return bool(a.get('part_instance')) and a.get('part_instance') == b.get('part_instance')
    return ignore_same_group and _group(a) == _group(b)


def _name(mesh, index):
    return mesh.get('label') or mesh.get('id') or f'part{index}'


def _box_of(shape):
    """The overlap's bounding box [xmin, ymin, zmin, xmax, ymax, zmax] in metres."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return list(bbox_limits(box))


def _volume_props(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return props


def part_properties(shape, props=None):
    props = props or _volume_props(shape)
    centre = props.CentreOfMass()
    return props.Mass(), (centre.X(), centre.Y(), centre.Z())


def inertia_matrix(weighted):
    """weighted: [(volume properties of a shape, density)] -> the 3x3 inertia matrix (kg m2) about the centre of mass of all of them, in the model axes."""
    from OCP.GProp import GProp_GProps
    total = GProp_GProps()
    for props, density in weighted:
        total.Add(props, density)
    matrix = total.MatrixOfInertia()
    return [[matrix.Value(row, column) for column in (1, 2, 3)] for row in (1, 2, 3)]


def _allowed(a, b, exclude):
    """False when the meshes a, b form one of the excluded pairs, named by mesh id or label."""
    names_a, names_b = {str(a.get('id')), str(a.get('label'))}, {str(b.get('id')), str(b.get('label'))}
    for pair in exclude:
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            first, second = str(pair[0]), str(pair[1])
            if (first in names_a and second in names_b) or (first in names_b and second in names_a):
                return False
    return True


def _boxes_overlap(a, b, margin):
    return all(a[i] - margin <= b[i + 3] and b[i] - margin <= a[i + 3] for i in range(3))


def mass_properties(parts):
    """parts: [(mesh, shape)] -> totals, per-material breakdown and centres. Reference parts are left out, and counted."""
    given = len(parts)
    parts = [row for row in parts if not row[0].get('reference_only')]
    if not parts:
        raise ValueError('Every part of the model is for reference only, so there is nothing to weigh')
    by_material, total_volume, volume_moment = {}, 0.0, [0.0, 0.0, 0.0]
    mass_total, mass_moment, unassigned, weighted = 0.0, [0.0, 0.0, 0.0], 0, []
    for mesh, shape in parts:
        props = _volume_props(shape)      # once: measuring a part with spline faces can be slow
        volume, centre = part_properties(shape, props)
        density, whole = mesh.get('density'), volume
        if (mesh.get('properties') or {}).get('Weld look') == 'simple' and volume > 0:      # a weld drawn as a thin line weighs what the weld does
            from mtstudio.kernel.geometry_bond_layer import filler_mass
            whole = filler_mass(mesh['properties'], 1.0)
        volume, scale = whole, whole / volume if volume else 1.0
        total_volume += volume
        volume_moment = [m + c * volume for m, c in zip(volume_moment, centre)]
        if density:
            mass = volume * density
            weighted.append((props, density * scale))
            mass_total += mass
            mass_moment = [m + c * mass for m, c in zip(mass_moment, centre)]
            row = by_material.setdefault(mesh.get('material', 'unnamed'), {'parts': 0, 'volume_m3': 0.0, 'mass_kg': 0.0})
            row['parts'] += 1
            row['volume_m3'] += volume
            row['mass_kg'] += mass
        else:
            unassigned += 1
    bounds = [min(m['bounds'][i] for m, _ in parts) for i in range(3)] + [max(m['bounds'][i + 3] for m, _ in parts) for i in range(3)]
    return {
        'parts': len(parts), 'parts_without_material': unassigned, 'reference_parts_left_out': given - len(parts),
        'total_volume_m3': total_volume,
        'total_mass_kg': mass_total,
        'centre_of_mass_m': [m / mass_total for m in mass_moment] if mass_total else None,
        'centre_of_volume_m': [m / total_volume for m in volume_moment] if total_volume else None,
        'inertia_kg_m2': inertia_matrix(weighted) if weighted else None,
        'by_material': {k: {kk: (round(vv, 9) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in by_material.items()},
        'bounds_m': bounds,
        'note': 'Mass and centre of mass count only parts with a material; unassigned parts are counted in parts_without_material.',
    }


def _cosmetic(spec):
    """A build spec with its modelled threads drawn as cosmetic ones; the same object when it has none."""
    if isinstance(spec, dict):
        made = {key: 'cosmetic' if key == 'detail' and value == 'modeled' else _cosmetic(value) for key, value in spec.items()}
        return made if any(made[key] is not spec[key] for key in spec) else spec
    if isinstance(spec, (list, tuple)) and any(isinstance(item, (dict, list, tuple)) for item in spec):
        made = [_cosmetic(item) for item in spec]
        return type(spec)(made) if any(new is not old for new, old in zip(made, spec)) else spec
    return spec


def without_helices(parts):
    """The (mesh, shape) pairs with every modelled thread as a cosmetic one. Two helices that lie on each other took 13 s for one M8 screw, and what the check
    asks of a threaded joint (the right thread, how far in) is read from the plain form."""
    from mtstudio.kernel.geometry_kernel import build_shape
    out = []
    for mesh, shape in parts:
        build = mesh.get('build')
        plain = _cosmetic(build) if build else build
        if plain is not build:
            try:
                shape = build_shape(plain)
            except (ValueError, KeyError):
                pass      # the part only builds with its helix: checked as it is
        out.append((mesh, shape))
    return out


def _rod_in_plain_hole(drawn, parts, i, j) -> bool:
    """One of two parts had its modelled thread taken off, and the other has no thread of any kind for it to go into."""
    plain = [drawn[at][1] is not parts[at][1] for at in (i, j)]
    if plain[0] == plain[1]:
        return False
    other = drawn[j if plain[0] else i][0]
    return not (other.get('properties') or {}).get('Thread') and not any(hole.get('thread') for hole in other.get('holes') or () if isinstance(hole, dict))


def interference(parts, *, ignore_same_group=None, clearance=0.0, time_budget=30.0, exclude=None, keep_shapes=False):
    """Pairs whose volumes overlap (and, if clearance > 0, pairs closer than that distance). `exclude`: pairs of part names never checked
    (a press fit, a thread engaged on purpose), either order; `time_budget` seconds caps the exact checks (the report says truncated).
    `keep_shapes`: each row also carries 'shape', the exact overlap, for drawing it (never part of a report that is written out). 'index': the
    two parts' places among those counted (the reference ones left out)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.true_distance import distance as true_distance
    given = len(parts)
    drawn = [row for row in parts if not row[0].get('reference_only')]
    parts = without_helices(drawn)
    margin = max(clearance, 0.0)
    order = sorted(range(len(parts)), key=lambda i: parts[i][0]['bounds'][0])
    candidates, same_group = [], 0
    for pos, i in enumerate(order):
        bi = parts[i][0]['bounds']
        for j in order[pos + 1:]:
            bj = parts[j][0]['bounds']
            if bj[0] - margin > bi[3]:
                break
            if _together(parts[i][0], parts[j][0], ignore_same_group):
                same_group += _boxes_overlap(bi, bj, margin)      # told in the report: two real clashes inside a sub-assembly read "0 of 0 pairs" (2026-12-13)
                continue
            if exclude and not _allowed(parts[i][0], parts[j][0], exclude):
                continue
            if _boxes_overlap(bi, bj, margin):
                candidates.append((i, j))
    from mtstudio.kernel.interference import WHY, engagement, meant
    started, overlaps, close, checked, unmeasured = time.monotonic(), [], [], 0, 0
    truncated = len(candidates) > MAX_CANDIDATES
    for i, j in candidates[:MAX_CANDIDATES]:
        if time.monotonic() - started > time_budget:
            truncated = True
            break
        checked += 1
        common = tuned_boolean(BRepAlgoAPI_Common, parts[i][1], parts[j][1])
        volume, where, box, shared = 0.0, None, None, common.Shape() if common.IsDone() else None
        if common.IsDone() and not common.Shape().IsNull():
            if _has_solid(common.Shape()):
                volume, where = part_properties(common.Shape())
                box = _box_of(common.Shape()) if volume > LEAST_VOLUME else None
        a, b = _name(parts[i][0], i), _name(parts[j][0], j)
        crossed = volume <= TOLERANCE_VOLUME and overlap_without_volume(parts[i][1], parts[j][1])
        if volume <= TOLERANCE_VOLUME and not crossed and _rod_in_plain_hole(drawn, parts, i, j):      # the plain form of a rod is its core: in a bore a little too small it looked free
            crossed = overlap_without_volume(drawn[i][1], drawn[j][1])
        if crossed and volume <= LEAST_VOLUME:      # once more, leaving the parts' tolerances as they are: that cut succeeds on some pairs the quick one does not
            volume, where, box, shared = _measured_again(parts[i][1], parts[j][1])
        if crossed and volume <= LEAST_VOLUME:
            unmeasured += 1    # the boolean failed, the meshes say they cross: report it rather than pass it
            ba, bb = _box_of(parts[i][1]), _box_of(parts[j][1])
            box = [max(ba[k], bb[k]) for k in range(3)] + [min(ba[k + 3], bb[k + 3]) for k in range(3)]     # where the two parts' boxes overlap
            overlaps.append({'a': a, 'b': b, 'index': (i, j), 'overlap_m3': 0.0, 'unmeasured': True, 'centre_m': [(box[k] + box[k + 3]) / 2 for k in range(3)], 'box_m': box,
                             'note': 'overlap found on the meshes; the exact boolean could not measure its volume'})
            continue
        if volume > TOLERANCE_VOLUME or crossed:      # the parts of a watch share 0.65 mm3 and still cannot be put together (2027-01-02)
            why = meant(parts[i], parts[j], shared)
            reach = None
            if why == WHY['thread']:
                screw = next((part for part in (parts[i], parts[j]) if (part[0].get('properties') or {}).get('Thread')), None)
                reach = engagement(*screw, shared) if screw else None
            overlaps.append({'a': a, 'b': b, 'index': (i, j), 'overlap_m3': volume, 'centre_m': list(where), 'box_m': box,   # where it is, so a fix can move the right way
                             **({'meant': why} if why else {}), **({'engagement_m': reach} if reach else {}), **({'shape': shared} if keep_shapes else {})})
        elif margin > 0:
            measure = true_distance(parts[i][1], parts[j][1])
            if measure.IsDone() and measure.Value() < clearance:
                near = [[point.X(), point.Y(), point.Z()] for point in (measure.PointOnShape1(1), measure.PointOnShape2(1))] if keep_shapes and measure.NbSolution() else None
                close.append({'a': a, 'b': b, 'distance_m': measure.Value(), **({'points_m': near} if near else {})})
    overlaps.sort(key=lambda row: (not row.get('unmeasured'), -row['overlap_m3']))     # unmeasured ones first: their size is unknown
    return {'pairs_checked': checked, 'unmeasured_overlaps': unmeasured, 'candidate_pairs': len(candidates), 'truncated': truncated,
            'ignored_same_group': ignore_same_group is not False, 'same_group_pairs_left_out': same_group, 'reference_parts_left_out': given - len(parts), 'interferences': overlaps,
            **({'clearance_m': clearance, 'too_close': sorted(close, key=lambda r: r['distance_m'])} if margin else {})}


def _measured_again(first, second):
    """(volume, middle, box, shape) of what two shapes share by the cut that changes neither; the volume is 0 when that gives nothing either."""
    from mtstudio.kernel.geometry_contact import shared_shape
    try:
        common = shared_shape(first, second)
        if common is None or common.IsNull() or not _has_solid(common):
            return 0.0, None, None, None
        volume, where = part_properties(common)
        return (volume, where, _box_of(common), common) if volume > LEAST_VOLUME else (0.0, None, None, None)
    except Exception:   # noqa: BLE001  (Open CASCADE fails on some faces: the pair stays one that could not be measured)
        return 0.0, None, None, None


PROXIMITY_MESH = (0.0005, 0.2)   # 0.1 mm: a bolt in a clearance hole (0.5 mm all round) is cleared without the exact boolean


def _meshed(shape):
    """A copy of the shape meshed for the proximity test (the copy, so the preview and export meshes of the shared shape are never changed)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from mtstudio.kernel.kernel_options import triangulate
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    triangulate(copy, *PROXIMITY_MESH)
    return copy


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    explorer, count = TopExp_Explorer(shape, TopAbs_FACE), 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _nodes_inside(faces, solid, skin, limit=400):
    """Whether any mesh node of these faces lies inside `solid`, deeper than SKIN (a node on its skin is a touch, not an overlap).
    `skin`: the faces of `solid` that these faces meet, the only ones a touching node can be on."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.occ_compat import occ_face
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    def deep(point):
        vertex = BRepBuilderAPI_MakeVertex(point).Vertex()
        return all(gap.Value() > SKIN for gap in (BRepExtrema_DistShapeShape(vertex, face) for face in skin) if gap.IsDone())
    classifier = BRepClass3d_SolidClassifier(solid)
    for face in faces:
        face = occ_face(face)
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        step = max(1, mesh.NbNodes() // max(1, limit // max(1, len(faces))))
        for index in range(1, mesh.NbNodes() + 1, step):
            point = mesh.Node(index).Transformed(location.Transformation())
            classifier.Perform(point, 1e-6)
            if classifier.State() == TopAbs_IN and deep(point):
                return True
    return False


def overlap_without_volume(a, b):
    """For a pair whose exact boolean gave no solid (it fails on some helical thread faces): True when their meshed skins cross
    (BRepExtrema_ShapeProximity at zero tolerance) and a mesh point of one lies inside the other, so the pair is reported as an
    overlap whose volume could not be measured instead of silently passing."""
    from OCP.BRepExtrema import BRepExtrema_ShapeProximity
    try:
        first, second = _meshed(a), _meshed(b)
        proximity = BRepExtrema_ShapeProximity(first, second, 0.0)
        proximity.Perform()
        if not proximity.IsDone():
            return False
        hits = [proximity.GetSubShape1(i) for i in range(_faces(first)) if proximity.OverlapSubShapes1().IsBound(i)]
        other = [proximity.GetSubShape2(i) for i in range(_faces(second)) if proximity.OverlapSubShapes2().IsBound(i)]
        return _nodes_inside(hits, second, other) or _nodes_inside(other, first, hits)
    except Exception:
        return False


def min_clearance(parts, *, ignore_same_group=None, time_budget=20.0):
    """Smallest gap in metres between two parts (0 when they touch or overlap); None with fewer than two parts to compare."""
    from mtstudio.kernel.true_distance import distance as true_distance

    def box_gap(a, b):   # a lower bound on the distance: the gap between the bounding boxes
        return sum(max(a[i] - b[i + 3], b[i] - a[i + 3], 0.0) ** 2 for i in range(3)) ** 0.5

    parts = [row for row in parts if not row[0].get('reference_only')]
    pairs = [(box_gap(parts[i][0]['bounds'], parts[j][0]['bounds']), i, j) for i in range(len(parts)) for j in range(i + 1, len(parts))
             if not _together(parts[i][0], parts[j][0], ignore_same_group)]
    best, started = None, time.monotonic()
    for gap, i, j in sorted(pairs):
        if (best is not None and gap >= best) or time.monotonic() - started > time_budget:
            break   # every remaining pair is further apart than the best found
        measure = true_distance(parts[i][1], parts[j][1])
        if measure.IsDone() and (best is None or measure.Value() < best):
            best = measure.Value()
            if best <= 0:
                break
    return best


def _has_solid(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    return TopExp_Explorer(shape, TopAbs_SOLID).More()


def analyze_model(root, source_path, *, ignore_same_group=None, clearance=0.0, time_budget=30.0, meshes=None, exclude=None):
    """Mass properties and interference of the model's solids: all of them, or `meshes` when given (the export's body subset)."""
    from mtstudio.kernel.geometry_export import evaluated_meshes, _shapes
    warnings = []
    if meshes is None:
        meshes, warnings = evaluated_meshes(root, source_path)
    from mtstudio.kernel.mesh_origin import mark_parts
    parts, skipped = _shapes(mark_parts(meshes, root))
    if not parts:
        raise ValueError('Nothing to analyse: the model produced no reconstructible solids')
    found = interference(parts, ignore_same_group=ignore_same_group, clearance=clearance, time_budget=time_budget, exclude=exclude)
    rows = found['interferences']      # a screw in its thread is not a clash: it has a list of its own, with how far it reaches in
    found['interferences'], found['expected'] = [row for row in rows if not row.get('meant')], [row for row in rows if row.get('meant')]
    return {'source_path': source_path, 'skipped': skipped, 'warnings': warnings, 'mass_properties': mass_properties(parts), 'interference': found}
