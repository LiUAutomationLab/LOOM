"""What a feature preview removes and adds, as real solids (F-c): the material of the bodies before the change that the bodies after it no longer fill (red),
and the material the bodies after it fill that the ones before did not (green). Both are Boolean Cuts of the exact shapes, so a hole removes a cylinder, a fillet
removes a thin sliver at each edge, a pad adds a slab.

Only the preview path asks for this (/api/library/preview-difference), after the preview's own build is in, and it never runs for a commit. The work is done in an
interruptible native worker (mtstudio.kernel.native_workers) so a newer preview, or the time limit, can stop it; whatever goes wrong the answer is "no exact
difference" and the window keeps its browser-side estimate (ui/src/previewDiff.js).
"""
from __future__ import annotations

import json
import threading

MAX_BODIES = 6          # more changed bodies than this on either side: not worth a Boolean on a preview, the estimate stands
MIN_VOLUME = 1e-12      # m3 (1 mm3 is 1e-9): less material than this is a numerical sliver, not a change
BUDGET = 1.5            # seconds the Booleans may take before the preview gives up on the exact tint
GRID = 1e-7             # m: the vertices of the reply are whole multiples of this from the first vertex (small integers, they gzip well)
PREFIX = 'preview-difference|'


def _key(row):
    spec = row.get('build')
    return json.dumps(spec, sort_keys=True, separators=(',', ':')) if spec else None


def changed_specs(before_rows, after_rows):
    """(before keys, after keys): the build specs of the solids that are in only one of the two builds, as canonical JSON text. A solid whose spec is in both
    is the same body (the same build gives the same shape) and is left out; a body with no spec cannot be rebuilt, so None is returned for a change that
    involves one (the exact difference is not possible)."""
    before = [_key(row) for row in before_rows or []]
    after = [_key(row) for row in after_rows or []]
    if any(k is None for k in before) or any(k is None for k in after):
        return None
    keep = list(after)
    only_before = []
    for k in before:
        if k in keep:
            keep.remove(k)
        else:
            only_before.append(k)
    return only_before, keep


# ---------------------------------------------------------------- moves (hands-on HA-14, 2026-12-08)
# A Mate or a joint moves a part: the part before and after is the same body, so "takes away 3,516,251 mm3 - adds 3,516,251 mm3 - 6 new faces" (the
# Booleans of a body and its moved copy) said nothing true. When every changed body is one that was there before, moved, the reply says how far each
# moved and turned instead, and no Boolean is run.
RIGID_KINDS = ('mate', 'frame', 'translate', 'rotate', 'place')


def _rigid(spec):
    """(the build under the spec's rigid moves, those moves as one gp_Trsf): a part a mate moved, and the part it moved."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.geometry_kernel import _trsf_of
    total = gp_Trsf()
    while isinstance(spec, dict) and spec.get('op') == 'transform' and spec.get('kind') in RIGID_KINDS:
        step = _trsf_of(spec)
        if abs(step.ScaleFactor() - 1.0) > 1e-12 or step.IsNegative():
            break
        total = total.Multiplied(step)
        spec = spec['base']
    return json.dumps(spec, sort_keys=True, separators=(',', ':')), total


def _centre(row):
    bounds = row.get('bounds')
    return [(bounds[i] + bounds[i + 3]) / 2 for i in range(3)] if bounds and len(bounds) == 6 else None


def _part_name(row):
    """The part a moved body belongs to, as the note names it (HA-14): the module of the body before it moved ('cup' of 'cup.solid'), since after the
    move the body is the mate's output ('fit.solid'); a body in a list keeps its Name ('Down tube')."""
    label, identifier = str(row.get('label') or ''), str(row.get('id') or '')
    port = str((row.get('provenance') or {}).get('output_port') or '')
    if label and port and not label.startswith(port):       # a Name property, not the output's own name
        return label
    if identifier.startswith('geometry_mt_outputs.'):      # a body that is an output of the model itself: its own name
        return identifier.split('.', 1)[1]
    module = identifier.split('.' + port, 1)[0] if port and '.' + port in identifier else identifier.rsplit('.', 1)[0]
    return module.rsplit('.', 1)[-1] if '.' in identifier else label      # 'algorithm.cup' -> 'cup'


def moves(before_rows, after_rows, before_keys, after_keys):
    """[{'label', 'distance' (m), 'angle' (rad)}] when every changed body is a body of before moved rigidly (paired one to one), else None. The distance
    is how far the middle of the body went; the angle how far it turned."""
    import math
    from OCP.gp import gp_Pnt
    if not before_keys or len(before_keys) != len(after_keys):
        return None
    rows = {}
    for row in before_rows or []:
        rows.setdefault(_key(row), row)
    after_of = {}
    for row in after_rows or []:
        after_of.setdefault(_key(row), row)
    left = [(key, *_rigid(json.loads(key))) for key in before_keys]
    out = []
    for key in after_keys:
        base, placed = _rigid(json.loads(key))
        match = next((item for item in left if item[1] == base), None)
        if match is None:
            return None
        left.remove(match)
        before_key, _, was = match
        centre = _centre(rows.get(before_key) or {})
        step = placed.Multiplied(was.Inverted())      # from where it was to where it is
        distance = 0.0
        if centre is not None:
            moved = gp_Pnt(*centre).Transformed(step)
            distance = math.dist(centre, [moved.X(), moved.Y(), moved.Z()])
        try:
            angle = step.GetRotation().GetRotationAngle()
        except Exception:      # noqa: BLE001 - the turn is a bonus: the distance stands
            angle = 0.0
        out.append({'label': str((after_of.get(key) or {}).get('label') or ''), 'part': _part_name(rows.get(before_key) or after_of.get(key) or {}),
                    'distance': distance, 'angle': abs(angle)})
    return out


def _group(keys):
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    shapes = list_of_shape()
    for key in keys:
        shapes.Append(build_shape(json.loads(key)))
    return shapes


def _cut(arguments, tools):
    """arguments - tools as a shape, built without changing either (the shapes are shared with the kernel's cache), or None when nothing is left."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tune
    if arguments.Size() == 0:
        return None
    operation = BRepAlgoAPI_Cut()
    operation.SetArguments(arguments)
    operation.SetTools(tools)
    tune(operation)
    operation.SetNonDestructive(True)
    operation.Build()
    if not operation.IsDone():
        raise ValueError('The difference could not be built')
    shape = operation.Shape()
    if shape.IsNull():
        return None
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    if props.Mass() < MIN_VOLUME:
        return None
    return shape, props.Mass()


def _mesh(shape):
    """The shape's triangles as the compact reply: whole numbers of GRID from `o`. The mesh is as coarse as a preview body's (0.2% of the size)."""
    import math
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_mesh import solid_mesh
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    x0, y0, z0, x1, y1, z1 = bbox_limits(box)
    mesh = solid_mesh(shape, deflection=max(1e-5, math.dist((x0, y0, z0), (x1, y1, z1)) * 0.002), angular=0.5)
    return pack(mesh['vertices'], mesh['triangles'])


def pack(vertices, triangles):
    """{o, v, t}: `o` the first vertex, `v` flat whole numbers of GRID from it, `t` flat vertex numbers. Vertices that sit at one place are one vertex."""
    if not vertices or not triangles:
        return None
    ox, oy, oz = vertices[0]
    index, flat, numbers = {}, [], []
    for x, y, z in vertices:
        q = (round((x - ox) / GRID), round((y - oy) / GRID), round((z - oz) / GRID))
        if q not in index:
            index[q] = len(flat) // 3
            flat.extend(q)
        numbers.append(index[q])
    return {'o': [ox, oy, oz], 'g': GRID, 'v': flat, 't': [numbers[i] for tri in triangles for i in tri]}


MAX_FACES = 400         # more faces than this in the changed bodies: the face tint is skipped (the volumes still come)
ON_SURFACE = 2e-6       # m: a sample this close to a body's skin is on it
SAMPLES = 3             # triangles sampled on each face (a centre and three inner corners each)
FACE_TIME = 0.6         # seconds the face tint may take (the volumes are already in by then)


def _sample_points(vertices, triangles, start, end):
    """Up to SAMPLES points spread over the triangles start..end of a face mesh: their centres (inside the face, not on its rim)."""
    count = end - start
    picks = sorted({start + (count * (k * 2 + 1)) // (SAMPLES * 2) for k in range(SAMPLES)}) if count else []
    out = []
    for t in picks:
        a, b, c = (vertices[i] for i in triangles[t])
        centre = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3)
        out.append(centre)
        for corner in (a, b, c):      # and each corner pulled a fifth of the way in: a face that grew past an old edge shows there
            out.append(tuple(corner[k] * 0.8 + centre[k] * 0.2 for k in range(3)))
    return out


def _new_faces(fresh, gone_shapes):
    """The faces of the bodies after the change that were not on the skin of the bodies before it (a hole's wall, a pad's sides, a fillet's strip): their triangles as a
    compact mesh and their count, or None. A face counts as old when every sample on its surface lies on a surface of the changed bodies before. A trimmed old face (a top
    face with a hole in it) is old: the new wall beside it is what is tinted. When no body was there before (a new body) the added volume says it all and nothing is tinted."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_FACE, TopAbs_ON
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_mesh import solid_mesh
    from mtstudio.kernel.occ_compat import occ_face
    if not gone_shapes:
        return None
    import time
    deadline = time.monotonic() + FACE_TIME
    classifiers = [BRepClass3d_SolidClassifier(shape) for shape in gone_shapes]
    vertices, triangles, faces = [], [], 0
    for shape in fresh:
        mesh = solid_mesh(shape, deflection=1e-4, angular=0.5)
        if len(mesh['face_ends']) > MAX_FACES:
            return None
        explorer, start = TopExp_Explorer(shape, TopAbs_FACE), 0
        for end in mesh['face_ends']:
            if not explorer.More():
                break
            face = occ_face(explorer.Current())
            explorer.Next()
            if time.monotonic() > deadline:
                return None
            if end > start:
                old = True
                for point in _sample_points(mesh['vertices'], mesh['triangles'], start, end):
                    near = BRepExtrema_DistShapeShape(face, BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())    # the point moved onto the true surface (a faceted cylinder's centres sit a little inside)
                    if not near.IsDone():
                        continue
                    onto = near.PointOnShape1(1)
                    on_a_skin = False
                    for classifier in classifiers:
                        classifier.Perform(onto, ON_SURFACE)
                        if classifier.State() == TopAbs_ON:
                            on_a_skin = True
                            break
                    if not on_a_skin:
                        old = False
                        break
                if not old:
                    base = len(vertices)
                    seen = {}
                    for tri in mesh['triangles'][start:end]:
                        for index in tri:
                            if index not in seen:
                                seen[index] = len(vertices)
                                vertices.append(mesh['vertices'][index])
                        triangles.append([seen[i] for i in tri])
                    faces += 1
            start = end
    packed = pack(vertices, triangles) if faces else None
    return (packed, faces) if packed else None


def compute(before_keys, after_keys):
    """{'removed': mesh, 'removed_volume': m3, 'added': mesh, 'added_volume': m3, 'faces': mesh, 'face_count': n}, each part only when there is something (an empty change is {}).
    `faces` are the new surfaces of the bodies after the change that lie where no surface was before (a hole's wall), for the green tint. Runs inside a native worker
    (native_workers task 'difference') or, with no worker, in this process."""
    from mtstudio.kernel.geometry_kernel import build_shape
    gone, fresh = _group(before_keys), _group(after_keys)
    out = {}
    for name, arguments, tools in (('removed', gone, fresh), ('added', fresh, gone)):
        found = _cut(arguments, tools)
        if found is not None:
            mesh = _mesh(found[0])
            if mesh is not None:
                out[name], out[name + '_volume'] = mesh, found[1]
    try:
        faces = _new_faces([build_shape(json.loads(key)) for key in after_keys], [build_shape(json.loads(key)) for key in before_keys])
    except Exception:       # the face tint is a bonus: the volumes stand without it
        faces = None
    if faces:
        out['faces'], out['face_count'] = faces
    return out


def cancel_running():
    """Stop every preview difference that is under way (a newer preview, or any build, is about to want the workers)."""
    from mtstudio.language import mt_cancel
    return mt_cancel.cancel_prefix(PREFIX)


def difference(path, before_rows, after_rows, max_bodies=MAX_BODIES, budget=BUDGET):
    """The exact difference of two builds' mesh rows as the preview reply: {'exact': True, ...} (removed/added left out when empty), or {'exact': False,
    'why': text} when it could not be made in the time (the window then keeps its estimate). The limits suit a live edit; a one-off compare (Optimise) passes wider ones."""
    from mtstudio.kernel import native_workers
    from mtstudio.language import mt_cancel
    changed = changed_specs(before_rows, after_rows)
    if changed is None:
        return {'exact': False, 'why': 'a body has no build to repeat'}
    before_keys, after_keys = changed
    if not before_keys and not after_keys:
        return {'exact': True}
    try:
        moving = moves(before_rows, after_rows, before_keys, after_keys)
    except Exception:      # noqa: BLE001 - not read as moves: the Booleans say what changed
        moving = None
    if moving is not None:
        return {'exact': True, 'moves': moving}
    if len(before_keys) > max_bodies or len(after_keys) > max_bodies:
        return {'exact': False, 'why': 'too many bodies changed'}
    cancel_running()    # one at a time: an earlier preview's difference is out of date now
    pair = mt_cancel.begin(PREFIX + str(path))
    timer = threading.Timer(budget, pair[0].cancelled.set)
    timer.daemon = True
    timer.start()
    try:
        if native_workers.interactive():
            found = native_workers.run('difference', 'Preview difference', before_keys, after_keys)
        else:
            found = compute(before_keys, after_keys)
        return {'exact': True, **found}
    except mt_cancel.BuildCancelled:
        return {'exact': False, 'why': 'superseded or too slow'}
    except Exception as error:      # a Boolean that fails is no reason to bother the person: the estimate stays
        return {'exact': False, 'why': str(error)[:200]}
    finally:
        timer.cancel()
        mt_cancel.end(pair)


# ---------------------------------------------------------------- whole designs (Optimise compare, OPT-017)
# A design of a study moves parts as well as changing them: a taller table raises its top. Compared in place, the raised top was all red (the old one)
# and all green (the new one), hiding a 2 mm thinner top. Here a body that only moved is left out of the Booleans and reported as a move, and a body
# that moved and changed is compared with its old shape put where the new one is, so the colours show only material that really changed.

def _chain(spec):
    """(the rigid moves around a build, outermost first, as JSON texts without their base; the base build)."""
    moves_found = []
    while isinstance(spec, dict) and spec.get('op') == 'transform' and spec.get('kind') in RIGID_KINDS:
        moves_found.append(json.dumps({k: v for k, v in spec.items() if k != 'base'}, sort_keys=True, separators=(',', ':')))
        spec = spec.get('base')
    return moves_found, spec


def _replace_base(spec, base):
    """`spec` (rigid moves around a build) with `base` as the build inside its moves."""
    import copy
    spec = copy.deepcopy(spec)
    node = spec
    while isinstance(node.get('base'), dict) and node['base'].get('op') == 'transform' and node['base'].get('kind') in RIGID_KINDS:
        node = node['base']
    node['base'] = base
    return spec


def own_frame(start_rows, design_rows):
    """(start rows, design rows, moved): the rows to give `difference`, with bodies that only moved left out and the old shape of a body that moved
    and changed placed where the new one is; `moved` lists each moved body {id, label, part, from, to, distance, changed} for the 3D view's arrows."""
    import math
    by_id = {}
    for row in start_rows or []:
        by_id.setdefault(str(row.get('id')), row)
    start_out, design_out, moved = [], [], []
    used = set()
    for row in design_rows or []:
        old = by_id.get(str(row.get('id')))
        spec, old_spec = row.get('build'), (old or {}).get('build')
        if not old or not isinstance(spec, dict) or not isinstance(old_spec, dict) or _key(old) == _key(row):
            design_out.append(row)
            continue
        chain, base = _chain(spec)
        old_chain, old_base = _chain(old_spec)
        if not chain and not old_chain or chain == old_chain:
            design_out.append(row)   # changed in place: the Booleans show it as it is
            continue
        used.add(str(row.get('id')))
        a, b = _centre(old), _centre(row)
        item = {'id': str(row.get('id')), 'label': str(row.get('label') or ''), 'part': _part_name(old), 'from': a, 'to': b,
                'distance': math.dist(a, b) if a and b else 0.0, 'changed': base != old_base}
        moved.append(item)
        if base != old_base and chain:
            start_out.append({**old, 'build': _replace_base(spec, old_base)})
            design_out.append(row)
    start_out += [row for row in start_rows or [] if str(row.get('id')) not in used]
    return start_out, design_out, moved
