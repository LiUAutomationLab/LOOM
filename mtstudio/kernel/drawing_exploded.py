"""Exploded views and the assembly sequence of a general assembly drawing (RoadBike drawings, findings F44).

The components are the assembly's outputs (frame, fork, rear wheel ...), in the order the assembly builds them, which is the order
its author put them together. Bought items in a bag output (the fasteners) go with the component they sit nearest to; wires (hoses
and cables) are left out of the exploded view, as they run between components.

The first component (the frame) stays where it is. Every other one moves along the axis of the joint that placed it (the mate a
joint leaves in the build: the fork down the head tube, the seatpost up the seat tube, a wheel out along its axle, a bottle out of
its cage), away from the frame, by GAP plus AXIAL times its own length along that axis. A component placed without a joint moves
straight away from the frame's centre, by EXPLODE times its distance plus GAP, the distance across counted SIDEWAYS times (a bike,
a frame, a machine on its side are flat: across, the parts are close together and need more room to read).
"""
import math

EXPLODE = 0.8
SIDEWAYS = 3.0
GAP = 0.15         # metres
AXIAL = 0.6


def _centre(mesh):
    b = mesh.get('bounds') or [0.0] * 6
    return ((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2)


def _bought(mesh):
    props = mesh.get('properties') or {}
    return bool(props.get('Part number') or props.get('Wire'))


def components(meshes):
    """[{'name', 'parts': [mesh indices], 'fasteners': [mesh indices], 'joint': text}] in build order, and the left-out wire indices."""
    from mtstudio.kernel.drawing_fabrication import _words
    groups, order = {}, []
    for index, mesh in enumerate(meshes):
        if 'Weld size' in (mesh.get('properties') or {}):
            key = str(mesh.get('output_port') or 'part').split('[')[0]       # a weld bead goes with its weldment
        else:
            key = str(mesh.get('output_port') or mesh.get('label') or 'part').split('[')[0]
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(index)
    made, loose, wires = [], [], []
    for key in order:
        indices = groups[key]
        if all(_bought(meshes[i]) or 'Weld size' in (meshes[i].get('properties') or {}) for i in indices) and len(indices) > 1:
            for i in indices:                 # a bag of bought items: each one joins a component below
                (wires if (meshes[i].get('properties') or {}).get('Wire') else loose).append(i)
            continue
        made.append({'name': _words(key), 'parts': indices, 'fasteners': [], 'joint': _joint(meshes[indices[0]])})
    if not made:
        return [], wires
    centres = [[_centre(meshes[i]) for i in c['parts']] for c in made]

    def touches(a, b, slack=0.003):
        return all(a[k] - slack <= b[k + 3] and b[k] - slack <= a[k + 3] for k in range(3))
    for i in loose:                           # a screw fastens the last-fitted component it touches onto the ones before it (a cage
        box = meshes[i].get('bounds') or [0.0] * 6   # screw goes with the cage, not the frame); none touched: the nearest one
        touching = [k for k, c in enumerate(made) if any(touches(box, meshes[j].get('bounds') or [0.0] * 6) and _meets(meshes[i], meshes[j])
                                                          for j in c['parts'])]
        if touching:
            best = max(touching)
        else:
            c = _centre(meshes[i])
            best = min(range(len(made)), key=lambda k: min(math.dist(c, p) for p in centres[k]))
        made[best]['fasteners'].append(i)
    return made, wires


def _meets(screw, body, gap=0.0005):
    """True when a screw holds a body: their exact shapes come within `gap` of each other anywhere but the top of the screw's head
    (a bottle resting on the cage screws' heads is not held by them). The head is the wider end of the screw's long axis."""
    try:
        import numpy
        from mtstudio.kernel.true_distance import distance as true_distance
        from mtstudio.kernel.geometry_kernel import shape_of
        measure = true_distance(shape_of(screw), shape_of(body))
        if not (measure.IsDone() and measure.Value() <= gap):
            return False
        v = numpy.asarray(screw.get('vertices') or (), dtype=float).reshape(-1, 3)
        if len(v) < 4:
            return True
        centre = v.mean(axis=0)
        axis = numpy.linalg.eigh(numpy.cov((v - centre).T))[1][:, 2]
        t = (v - centre) @ axis
        radial = numpy.linalg.norm((v - centre) - numpy.outer(t, axis), axis=1)
        wide = lambda end: radial[numpy.abs(t - end) < 0.001].max(initial=0.0)
        head = t.max() if wide(t.max()) >= wide(t.min()) else t.min()     # the wider end: the head
        for k in range(1, measure.NbSolution() + 1):
            q = measure.PointOnShape1(k)
            if abs((numpy.array([q.X(), q.Y(), q.Z()]) - centre) @ axis - head) > 0.0005:
                return True                    # a contact below the head's top: under the head or on the thread
        return False
    except Exception:
        return True


def _joint(mesh):
    """How the assembly placed a component: the joint step that moved it, in words ('Frame on axle (rigid joint)'), or ''."""
    from mtstudio.kernel.drawing_fabrication import _words
    for link in mesh.get('mt_call_chain') or ():
        source = str(link.get('source_path') or '')
        if 'Joint' in source.rsplit('/', 1)[-1]:
            kind = source.rsplit('/', 1)[-1].removesuffix('.mt')
            name = str(link.get('instance_path') or '').rsplit('.', 1)[-1]
            return f'{_words(name)} ({_words(kind).lower()})'
    return ''


AXIS_JOINTS = ('Revolute', 'Prismatic', 'Cylindrical', 'Screw', 'Slider', 'Hinge')


def joint_axis(mesh):
    """The world axis of the joint that placed a body: the first mate in its build that moves it (a steering mate at angle 0 that
    leaves it where it is is passed over), or None. A rigid joint's axis counts only when it turned the part onto it (a seatpost
    into the seat tube); a rigid joint that only moved the part has no direction to explode along."""
    kind = next((str(link.get('source_path') or '').rsplit('/', 1)[-1] for link in mesh.get('mt_call_chain') or ()
                 if 'Joint' in str(link.get('source_path') or '').rsplit('/', 1)[-1]), '')
    turns = any(word in kind for word in AXIS_JOINTS)
    spec = mesh.get('build')
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        if spec.get('kind') == 'mate':
            moves = (spec.get('from_origin') != spec.get('to_origin') or spec.get('from_axis') != spec.get('to_axis')
                     or abs(float(spec.get('angle') or 0.0)) > 1e-9 or abs(float(spec.get('offset') or 0.0)) > 1e-12)
            if moves and spec.get('to_axis') and (turns or spec.get('from_axis') != spec.get('to_axis')):
                a = [float(c) for c in spec['to_axis']]
                n = math.sqrt(sum(c * c for c in a)) or 1.0
                return tuple(c / n for c in a)
            if moves:
                return None
        spec = spec.get('base')
    return None


def offsets(meshes, made):
    """{mesh index: (dx, dy, dz)} moving each component (and its fasteners) out from the assembly's centre."""
    everything = [i for c in made for i in c['parts']]
    if not everything:
        return {}
    lo = [min((meshes[i].get('bounds') or [0] * 6)[k] for i in everything) for k in range(3)]
    hi = [max((meshes[i].get('bounds') or [0] * 6)[k + 3] for i in everything) for k in range(3)]
    flat = min(range(3), key=lambda k: hi[k] - lo[k])        # the thin direction of the assembly (a bike: across)
    centre_of = lambda c: [sum(p[k] for p in pts) / len(pts) for pts in [[_centre(meshes[i]) for i in c['parts']]] for k in range(3)]
    middle = centre_of(made[0])                              # the base component stays put
    moved = {i: (0.0, 0.0, 0.0) for i in made[0]['parts'] + made[0]['fasteners']}
    stack = []                                               # (axis, centre, shift) of the components moved along a joint axis
    for c in made[1:]:
        centre = centre_of(c)
        axis = joint_axis(meshes[c['parts'][0]])
        if axis is not None:                                 # along its joint's axis, away from the frame
            away = sum((centre[k] - middle[k]) * axis[k] for k in range(3))
            if abs(away) < 0.01:                             # level with the frame along it (a wheel on its axle): out on the + side
                away = 1.0
            pts = [v for i in c['parts'] for v in (meshes[i].get('vertices') or [])[:4000]]
            span = 0.0
            if pts:
                along = [sum(float(p[k]) * axis[k] for k in range(3)) for p in pts] if isinstance(pts[0], (list, tuple)) else []
                span = (max(along) - min(along)) if along else 0.0
            reach = GAP + AXIAL * span
            shift = tuple(axis[k] * reach * (1 if away > 0 else -1) for k in range(3))
            # stacked on the last earlier component on the same axis line (a tyre on its wheel, a thru-axle through both) or the one it
            # is mounted on (a pedal on its crank, inside the crank's box), moving the same way: out past it
            for earlier_axis, earlier_centre, earlier_shift, box in reversed(stack):
                if abs(sum(earlier_axis[k] * axis[k] for k in range(3))) > 0.99 and sum(earlier_shift[k] * shift[k] for k in range(3)) > 0:
                    off = [centre[k] - earlier_centre[k] for k in range(3)]
                    along = sum(off[k] * axis[k] for k in range(3))
                    coaxial = math.sqrt(max(sum(o * o for o in off) - along * along, 0.0)) < 0.05
                    inside = all(box[k] - 0.01 <= centre[k] <= box[k + 3] + 0.01 for k in range(3))
                    if coaxial or inside:
                        shift = tuple(earlier_shift[k] + shift[k] for k in range(3))
                        break
            bounds = [meshes[i].get('bounds') or [0.0] * 6 for i in c['parts']]
            stack.append((axis, centre, shift, [min(b[k] for b in bounds) for k in range(3)] + [max(b[k + 3] for b in bounds) for k in range(3)]))
            for i in c['parts'] + c['fasteners']:
                moved[i] = shift
            continue
        d = [(centre[k] - middle[k]) * (SIDEWAYS if k == flat else 1.0) for k in range(3)]
        length = math.sqrt(sum(x * x for x in d))
        if length < 1e-6:                                    # at the centre: out sideways
            d, length = [1.0 if k == flat else 0.0 for k in range(3)], 1.0
        reach = EXPLODE * length + GAP
        shift = tuple(d[k] / length * reach for k in range(3))
        for i in c['parts'] + c['fasteners']:
            moved[i] = shift
    return moved


def exploded_compound(shapes_by_index, moved):
    """A compound of the shapes, each moved by its offset; shapes with no offset (wires) are left out."""
    from OCP.BRep import BRep_Builder
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound
    from OCP.gp import gp_Trsf, gp_Vec
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for index, shape in shapes_by_index.items():
        if index not in moved:
            continue
        trsf = gp_Trsf()
        trsf.SetTranslation(gp_Vec(*moved[index]))
        builder.Add(compound, shape.Moved(TopLoc_Location(trsf)))
    return compound


def sequence_table(meshes, made):
    """The assembly sequence: one row per component in build order, how it is placed and the screws that hold it."""
    rows = []
    for step, c in enumerate(made, 1):
        counts = {}
        # its screws: the loose ones that go with it and the ones built into it (a stem's faceplate screws), with their torques
        own = [i for i in c['parts'] if (meshes[i].get('properties') or {}).get('Part number') and len(c['parts']) > 1]
        for i in c['fasteners'] + own:
            props = meshes[i].get('properties') or {}
            number = str(props.get('Part number') or meshes[i].get('label') or 'screw').replace('ISO 4762 ', '').replace('ISO 4017 ', '')
            key = (number, str(props.get('Torque') or ''))
            counts[key] = counts.get(key, 0) + 1
        screws = ', '.join(f'{n}x {number}' + (f' @ {torque}' if torque else '') for (number, torque), n in counts.items())
        tight = next((str((meshes[i].get('properties') or {}).get('Torque')) for i in c['parts']
                      if (meshes[i].get('properties') or {}).get('Torque') and not (meshes[i].get('properties') or {}).get('Part number')), '')
        if tight:                             # the component itself is tightened (a thru-axle)
            screws = f'tighten to {tight}' + (f', {screws}' if screws else '')
        screws = screws or '-'
        rows.append((str(step), _fit(c['name'], 22), _fit(c['joint'] or '-', 34), _fit(screws, 44)))
    return {'title': 'ASSEMBLY SEQUENCE', 'columns': ('STEP', 'COMPONENT', 'PLACED BY', 'FASTENERS AND TORQUES'), 'rows': rows,
            'widths': [12.0, 44.0, 66.0, 84.0], 'left': [False, True, True, True], 'role': 'sequence', 'feature': 'assembly sequence'}


def _fit(text, size):
    text = str(text)
    return text if len(text) <= size else text[:size - 3] + '...'
