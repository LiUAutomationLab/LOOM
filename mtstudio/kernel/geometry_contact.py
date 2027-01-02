"""Contact between parts: which pairs touch, which run into each other, and by how much (Assemble > Contact, and contact during motion).

A pair is only looked at when their boxes (grown by the clearance) meet. Then BRepExtrema_ShapeProximity on meshed copies says whether their skins come
within the clearance of each other; a pair whose skins meet, or whose box lies inside the other's (one part wholly inside another), is measured exactly:
the volume they share (BRepAlgoAPI_Common) says they overlap, else the distance between them (BRepExtrema_DistShapeShape) says they touch or have a gap.

A contact set is a list of parts that may not pass through each other. Enabled, it is checked every time the model is built: an overlap is an error that
names the two parts, so Drive joints, a sweep and a motion study stop where the parts meet, as they stop at a joint's limits. Disabled, it only reports.
The same check run on every frame of a joint sweep is contact during motion (mtstudio.motion.assembly_study.motion_study).
"""
from __future__ import annotations

OVERLAP_VOLUME = 1e-12     # m3 (0.001 mm3): less shared volume than this is a touch, not an overlap


def _box(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return bbox_limits(box)


def _boxes_meet(a, b, margin):
    return all(a[i] - margin <= b[i + 3] and b[i] - margin <= a[i + 3] for i in range(3))


def _inside(a, b):
    return all(b[i] <= a[i] + 1e-12 and a[i + 3] <= b[i + 3] + 1e-12 for i in range(3))


def skins_within(first, second, distance):
    """Whether two meshed shapes come within `distance`; None when that cannot be told."""
    from OCP.BRepExtrema import BRepExtrema_ShapeProximity
    try:
        proximity = BRepExtrema_ShapeProximity(first, second, max(distance, 0.0))
        proximity.Perform()
        if proximity.IsDone():
            return proximity.OverlapSubShapes1().Size() > 0 or proximity.OverlapSubShapes2().Size() > 0
        return False if _has_mesh(first) and _has_mesh(second) else None      # Open CASCADE says "not done" when no two triangles are near, not only when it failed
    except Exception:   # noqa: BLE001
        return None


def _has_mesh(shape):
    """Every face of it is meshed."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.occ_compat import occ_face
    faces, count = TopExp_Explorer(shape, TopAbs_FACE), 0
    while faces.More():
        if BRep_Tool.Triangulation_s(occ_face(faces.Current()), TopLoc_Location()) is None:
            return False
        count += 1
        faces.Next()
    return count > 0


def _skins_meet(first, second, clearance, meshed=None):
    """Whether two skins may come within `clearance`: each mesh may stand off its skin, so a little further counts as well.
    `meshed(shape)` gives the shape's meshed copy; contacts() passes one that meshes each part once, not once per pair."""
    from mtstudio.kernel.geometry_analysis import PROXIMITY_MESH, _meshed
    meshed = meshed or _meshed
    return skins_within(meshed(first), meshed(second), max(clearance, 0.0) + 2 * PROXIMITY_MESH[0]) is not False      # could not tell: measure exactly


def holds(outer, inner):
    """Whether a body of `inner` lies in the material of `outer`, for two parts whose skins do not meet: one point of each body then tells."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_SOLID, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_vertex
    classifier, bodies = BRepClass3d_SolidClassifier(outer), TopExp_Explorer(inner, TopAbs_SOLID)
    while bodies.More():
        corner = TopExp_Explorer(bodies.Current(), TopAbs_VERTEX)
        if not corner.More():
            return True      # no point to ask about: measure exactly
        classifier.Perform(BRep_Tool.Pnt_s(occ_vertex(corner.Current())), 1e-7)
        if classifier.State() == TopAbs_IN:
            return True
        bodies.Next()
    return False


def shared_shape(first, second):
    """What two parts share, or None when the cut fails. Non-destructive: a check only measures, so the parts' tolerances are left as they were (a
    destructive Common grows them, and the same pair checked again then measured a slightly different volume)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape
    common = BRepAlgoAPI_Common()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(first)
    tools.Append(second)
    common.SetArguments(arguments)
    common.SetTools(tools)
    tune(common)
    common.SetNonDestructive(True)
    common.Build()
    return common.Shape() if common.IsDone() else None


def _shared_volume(first, second):
    """The volume two parts share and its middle."""
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    shared = shared_shape(first, second)
    if shared is None:
        return None, None
    props = GProp_GProps()
    volume_properties(shared, props)
    centre = props.CentreOfMass()
    return abs(props.Mass()), [centre.X(), centre.Y(), centre.Z()]


def _gap(first, second, where=False):
    """The distance between two shapes, and with where=True also the point midway between their nearest points (where they touch)."""
    from mtstudio.kernel.true_distance import distance as true_distance
    measure = true_distance(first, second)
    if not where:
        return measure.Value() if measure.IsDone() else None
    if not measure.IsDone() or measure.NbSolution() < 1:
        return None, None
    a, b = measure.PointOnShape1(1), measure.PointOnShape2(1)
    return measure.Value(), [(a.X() + b.X()) / 2, (a.Y() + b.Y()) / 2, (a.Z() + b.Z()) / 2]


SAME_POSE = 1e-9    # m (and rad x 1 m): two parts whose move relative to each other differs by less than this are in the same relative place


def _full(move):
    import numpy as np
    matrix = np.eye(4)
    if move is not None:
        matrix[:3, :] = np.asarray(move, float)
    return matrix


def _relative(first, second):
    """The move of `second` seen from `first` (both 3 x 4 moves from the model as drawn; None is no move): first^-1 * second, as 12 numbers."""
    import numpy as np
    return np.linalg.solve(_full(first), _full(second))[:3, :].ravel()


def _moved_point(point, old, new):
    """A point found when the pair's first part had move `old`, carried to where it is with move `new` (the pair moved together)."""
    import numpy as np
    if point is None:
        return None
    carried = _full(new) @ np.linalg.solve(_full(old), np.array([*point, 1.0]))
    return [float(v) for v in carried[:3]]


APART = 'apart'     # a pair whose boxes meet but whose skins stay further apart than the clearance: its exact gap is measured only if it can matter


def _pair(first, second, box_a, box_b, clearance, meshed):
    """(contact row without the names, or None; the gap this pair adds to the smallest gap, None, or APART) for two parts whose boxes meet."""
    if not (_skins_meet(first, second, clearance, meshed) or _inside(box_a, box_b) and holds(second, first) or _inside(box_b, box_a) and holds(first, second)):
        return None, APART
    volume, at = _shared_volume(first, second)
    volume = volume or 0.0
    if volume <= OVERLAP_VOLUME:
        gap, at = _gap(first, second, where=True)
    else:
        gap = 0.0
    smallest = gap if gap is not None else 0.0
    if volume > OVERLAP_VOLUME:
        return {'state': 'overlap', 'volume': volume, 'gap': 0.0, 'at': at}, smallest
    if gap is not None and gap <= clearance + 1e-9:
        return {'state': 'touch', 'volume': 0.0, 'gap': gap, 'at': at}, smallest
    return None, smallest


def contacts(parts, clearance=0.0, moves=None, memo=None, gaps=True):
    """parts: [(label, shape)]. Every pair that overlaps or comes within `clearance`: {'a', 'b', 'state': 'overlap' | 'touch', 'volume' (m3), 'gap' (m),
    'at': [x, y, z] where (the middle of the shared volume, or midway between the nearest points), for the 3D view's contact markers},
    and the smallest gap between any two parts (None when there are fewer than two; 0 when some pair touches or overlaps).

    A motion study checks the same parts frame after frame. It passes `moves` (per part: its rigid 3 x 4 move from the model as drawn, None for no
    move, or 'changed' when the part changed shape) and one `memo` dict for the whole study: a pair whose relative place is the same as when it was
    last measured (two parts on the same rigid body, or neither moved) keeps that answer, with its contact point carried along.
    `gaps=False` when only the rows matter: the distances between parts that stay apart, which are slow to find, are left out of the smallest gap."""
    import numpy as np
    from mtstudio.kernel.geometry_analysis import _meshed
    boxes = [_box(shape) for _, shape in parts]
    meshes = {}

    def meshed(shape):   # each part meshed once per check, not once for every pair it is in
        key = id(shape)
        if key not in meshes:
            meshes[key] = (shape, _meshed(shape))   # (the shape is kept alive, so its id is not reused while the check runs)
        return meshes[key][1]

    found, smallest, apart = [], None, []
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            first, second = parts[i][1], parts[j][1]
            if not _boxes_meet(boxes[i], boxes[j], clearance):
                box_gap = sum(max(boxes[i][k] - boxes[j][k + 3], boxes[j][k] - boxes[i][k + 3], 0.0) ** 2 for k in range(3)) ** 0.5
                smallest = box_gap if smallest is None else min(smallest, box_gap)   # a lower bound, good enough for "how far apart"
                continue
            rigid = memo is not None and moves is not None and not isinstance(moves[i], str) and not isinstance(moves[j], str)
            key = (i, j, parts[i][0], parts[j][0])   # by place too: two parts can share a label
            relative = _relative(moves[i], moves[j]) if rigid else None
            kept = memo.get(key) if rigid else None
            if kept is not None and float(np.max(np.abs(kept['relative'] - relative))) < SAME_POSE:
                row, gap = kept['row'], kept['gap']
                if row:
                    row = {**row, 'at': _moved_point(row['at'], kept['move'], moves[i])}
            else:
                row, gap = _pair(first, second, boxes[i], boxes[j], clearance, meshed)
                if rigid:
                    memo[key] = {'relative': relative, 'move': moves[i], 'row': row, 'gap': gap}
            if gap == APART:
                apart.append((first, second, memo.get(key) if rigid else None))
            elif gap is not None:
                smallest = gap if smallest is None else min(smallest, gap)
            if row:
                found.append({'a': parts[i][0], 'b': parts[j][0], **row})
    # The exact gaps of pairs that stay apart only matter when nothing touches: once some pair touches, the smallest gap is 0 whatever they are.
    for first, second, kept in apart if gaps else ():
        if smallest is not None and smallest <= 0.0:
            break
        gap = _gap(first, second)
        if kept is not None:
            kept['gap'] = gap   # the same relative place next frame: the same gap
        if gap is not None:
            smallest = gap if smallest is None else min(smallest, gap)
    return found, smallest


def label_of(solid, index):
    props = solid.get('properties') or {}
    for key in ('Name', 'Part number', 'Component', 'Assembly'):
        if props.get(key):
            return f'{props[key]} (part {index + 1})'
    return f'part {index + 1}'


def contact_set(raw):
    """ContactSet: the parts of solids may not run into each other. enabled true: an overlap is a warning naming the two parts (a drive stops there);
    false: nothing is checked. Outputs the smallest gap between the parts and how many pairs touch or overlap."""
    from mtstudio.kernel.geometry_kernel import _num, shape_of
    # tool guide TG-107 (2026-12-09): the parts are one list (solids); the older `solid` input was retired on 2026-12-22.
    # A part given twice is one part, not a pair that overlaps itself.
    given = [solid for solid in list(raw.get('solids') or []) if isinstance(solid, dict)]
    solids, seen = [], []
    for solid in given:
        shape = shape_of(solid)
        if any(shape.IsSame(other) for other in seen):
            continue
        seen.append(shape)
        solids.append(solid)
    if not solids:
        raise ValueError('A contact set needs its parts: click them (or Ctrl+A in the Browser picks every part)')
    first = solids[0]
    name = str(raw.get('name') or 'Contact set').strip() or 'Contact set'
    if not raw.get('enabled', True):
        return {'solid': first, 'gap': 0.0, 'contacts': 0}
    if len(solids) < 2:
        raise ValueError(f"Contact set {name!r} needs at least two parts")
    clearance = _num(raw.get('clearance', 0.0), 'clearance', nonnegative=True)
    parts = [(label_of(solid, i), shape_of(solid)) for i, solid in enumerate(solids)]
    found, smallest = contacts(parts, clearance)
    overlaps = [row for row in found if row['state'] == 'overlap']
    if overlaps:
        row = overlaps[0]
        more = f' (and {len(overlaps) - 1} more pair{"s" if len(overlaps) > 2 else ""})' if len(overlaps) > 1 else ''
        # told, and the parts stay on the screen so the place can be seen (gap audit AS-068); a drive or a study stops at the warning as it did
        first = {**first, 'warnings': [*(first.get('warnings') or []), f"Contact set {name!r}: {row['a']} runs into {row['b']} ({row['volume'] * 1e9:.3g} mm3 overlap){more}. "
                                       'The parts of a contact set stop each other: move the joint back, or disable the set']}
    return {'solid': first, 'gap': smallest or 0.0, 'contacts': len(found)}
