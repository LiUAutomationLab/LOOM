"""Read the joints of a model from its own joint steps, so Motion does not have to guess them by nudging parameters.

A model says how its parts move when it places them with joint steps: `Geometry.Joints.RevoluteJoint` (a hinge), `SliderJoint`, `CylindricalJoint`
(a hinge and a slide on one axis), `Geometry.Joints.RotateJoint` (one hinge of a chain), and `RigidJoint` (fixed to its parent). One build of the
model gives everything needed:

- the program trace has a row for every step, with the values it was given (its angle or offset, its limits, its parent part) and the solid it made;
- every rigid move leaves a transform layer on top of the part it moved (`build` of a mesh: a 'mate' layer for the frame joints, a 'rotate' layer
  for RotateJoint and RotateSolid). A part is moved by a step when its mesh carries that step's layer, and the layers above it are the moves made
  after it, which carry the step's axis to where it is in the model as built.

The joint is driven by the parameter the model binds to its angle or offset (`fold.angle = inputs.foldAngle;`). A RotateSolid bound so is read as
a hinge too (cable ends posed with the fold). A revolute or slider step whose angle is not a parameter has nothing to drive it: it is held where
it is and reported so. Steps inside a part's own file are part of how that part is drawn, not joints of the assembly.

The joints come out in the form `discover` makes by nudging (type, axis, pos, ratio, range, parts, riders), each marked with `source` 'joint step'
and the `step` it came from; rigid steps come out in `fixed`, so a part fixed to a moving part rides on that part's body.
"""
from __future__ import annotations

import math
import re

import numpy as np

HINGES = ('RevoluteJoint', 'RotateJoint')
SLIDES = ('SliderJoint',)
BOTH = ('CylindricalJoint',)
RIGID = ('RigidJoint',)
POSES = ('RotateSolid',)                     # a plain rotation, read as a hinge only when a parameter drives its angle
NOT_YET = ('BallJoint', 'PlanarJoint', 'PinSlotJoint', 'OriginJoint', 'AsBuiltJoint')
STEP_CLASSES = HINGES + SLIDES + BOTH + RIGID + POSES
SAME_AXIS = 1e-6


def _top_level(path):
    """'make_output.fold' -> 'fold'; a step inside a part, a loop or a branch (more dots or brackets) -> None."""
    head, _, name = path.partition('.')
    return name if head == 'make_output' and name and re.fullmatch(r'\w+', name) else None


def bindings(source):
    """{(step name, 'angle' | 'offset'): parameter} for the lines that bind a step's angle or offset straight to a parameter."""
    found = {(step, slot): parameter for step, slot, parameter in re.findall(r'\b(\w+)\.(angle|offset)\s*=\s*inputs\.(\w+)\s*;', source)}
    for row in mate_lines(source):      # hinge door.pin in frame.barrel turn inputs.open;
        for slot in ('angle', 'offset'):
            read = re.fullmatch(r'inputs\.(\w+)', row['binding_texts'].get(slot, '').strip())
            if read:
                found[row['id'], slot] = read[1]
    return found


def mate_lines(source):
    """The mates written as one line (language/mt_mate_lines)."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.language.mt_mate_lines import WORDS
    if not re.search(rf'(?m)(?:^|[;{{}}])\s*(?:{"|".join(WORDS)})\s+\w', source):
        return []
    try:
        return [row for row in parse_descriptor(source)['body'] if row.get('mate_line')]
    except ValueError:
        return []


def _layers(build):
    """The rigid moves on top of a part's build, the last one first (as `moves_of` reads them in the kernel)."""
    out = []
    while isinstance(build, dict) and build.get('op') == 'transform':
        out.append(build)
        build = build.get('base')
    return out


def _numbers(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (round(float(value), 9),)
    if isinstance(value, (list, tuple)):
        return tuple(x for item in value for x in _numbers(item))
    return (str(value),)


def signature(layer):
    """A transform layer without what it was applied to: two layers are the same step's when these match."""
    return tuple((key, _numbers(layer[key])) for key in sorted(layer) if key not in ('base', 'op'))


def _matrix(layer):
    """The 4 x 4 matrix of one transform layer (the kernel's own `_trsf_of`), or None for a mirror or a scale (not a pose)."""
    from mtstudio.kernel.geometry_kernel import _trsf_of
    trsf = _trsf_of(layer)
    if abs(trsf.ScaleFactor() - 1.0) > 1e-12 or trsf.IsNegative():
        return None
    m = np.eye(4)
    for i in range(3):
        for j in range(4):
            m[i, j] = trsf.Value(i + 1, j + 1)
    return m


def _after(layers):
    """The moves made after a step (the layers above it, the last one first) as one matrix: later o ... o first-after."""
    total = np.eye(4)
    for layer in layers:   # layers[0] is the last move: total = L0 @ L1 @ ...
        m = _matrix(layer)
        if m is None:
            return None
        total = total @ m
    return total


def _motion(layer, kind):
    """The axis line a step's layer turns or slides along, as it is right after that step: (point, unit direction), or None."""
    if layer.get('kind') == 'rotate':
        start, end = np.asarray(layer['axis_start'], float), np.asarray(layer['axis_end'], float)
        d = end - start
        return (start, d / np.linalg.norm(d)) if np.linalg.norm(d) > 0 else None
    if layer.get('kind') == 'mate':
        u = np.asarray(layer['to_axis'], float)
        u = u / np.linalg.norm(u)
        return np.asarray(layer['to_origin'], float) + float(layer.get('offset') or 0.0) * u, u
    return None


def _snap(v):
    a = np.where(np.abs(v) < 1e-9, 0.0, np.asarray(v, float))
    return a.tolist()


def _geometry_ids(value):
    if isinstance(value, dict):
        return [value['geometry_id']] if value.get('geometry_id') else []
    if isinstance(value, list):
        return [g for item in value for g in _geometry_ids(item)]
    return []


def read(meshes, trace, source, parameters):
    """{ joints, fixed, held, bound, steps } from one build: `meshes` {id: mesh with its build}, `trace` the program trace, `source` the model's
    MT text and `parameters` the model's parameter records. `bound` names the parameters that drive a joint step; `steps` is how many steps there are."""
    from mtstudio.language.mt_mate_lines import ring_lines
    binds, closed = bindings(source), ring_lines(mate_lines(source))
    by_param = {p.get('source_symbol') or p.get('label') or p['id']: p for p in parameters}
    rows = [row for row in trace if row.get('class') in STEP_CLASSES and _top_level(row.get('instance_path', ''))]
    rows += [row for row in trace if row.get('class') in NOT_YET and _top_level(row.get('instance_path', ''))]
    # every transform layer on top of each mesh, by signature -> (mesh, depth)
    chains = {key: _layers(mesh.get('build')) for key, mesh in meshes.items()}
    owners = {}
    for key, chain in chains.items():
        for depth, layer in enumerate(chain):
            owners.setdefault(signature(layer), []).append((key, depth))
    produced = {}   # geometry id -> the step that made it
    steps = []
    for row in rows:
        name, cls = _top_level(row['instance_path']), row['class']
        made = [b for out in (row.get('outputs') or {}).values() for b in (out if isinstance(out, list) else [out]) if isinstance(b, dict)]
        for b in made:
            if b.get('geometry_id'):
                produced[b['geometry_id']] = name
        if cls in NOT_YET:
            steps.append({'step': name, 'class': cls, 'unsupported': True})
            continue
        sigs = {signature(b['build']) for b in made if isinstance(b.get('build'), dict) and b['build'].get('op') == 'transform'}
        hits = {}
        for sig in sigs:
            for key, depth in owners.get(sig, []):
                hits.setdefault(key, depth)
        layer = next((b['build'] for b in made if isinstance(b.get('build'), dict) and b['build'].get('op') == 'transform'), None)
        steps.append({'step': name, 'class': cls, 'row': row, 'layer': layer, 'parts': hits,
                      'parent_ids': _geometry_ids((row.get('inputs') or {}).get('parent'))})
    # two steps can leave the same layer (a seal and a crown put on the same frame): a mesh hit by both at one depth is the one its own call chain names
    claims = {}
    for s in steps:
        for key, depth in (s.get('parts') or {}).items():
            claims.setdefault((key, depth), []).append(s)
    for (key, depth), claimants in claims.items():
        if len(claimants) < 2:
            continue
        chain_paths = {c.get('instance_path') for c in ((meshes[key].get('provenance') or {}).get('mt_call_chain') or [])}
        named = [c for c in claimants if c['row']['instance_path'] in chain_paths]
        for c in claimants:
            if named and c not in named:
                c['parts'].pop(key, None)
    joints, fixed, held, bound = [], [], [], set()
    by_step = {}
    steps.sort(key=lambda s: s['class'] in POSES)   # a joint step names the joint; a pose driven by the same parameter joins it
    for s in steps:
        if s.get('unsupported'):
            held.append({'step': s['step'], 'class': s['class'], 'why': 'this kind of joint is not simulated yet: its parts are held where they are'})
            continue
        name, cls, row, parts = s['step'], s['class'], s['row'], s['parts']
        if name in closed:
            held.append({'step': name, 'class': cls, 'parts': sorted(parts), 'why': f"it is one of the mates that close a ring ({', '.join(closed[name])}): "
                         'a ring is solved as one, which Motion does not simulate yet, so it is held where it is'})
            continue
        if not parts:
            continue   # its solid is not a part of the model as built (used for something else, or replaced later)
        slots = [('angle', 'hinge')] if cls in HINGES + POSES else [('offset', 'slide')] if cls in SLIDES else [('angle', 'hinge'), ('offset', 'slide')] if cls in BOTH else []
        driven = [(slot, kind, binds.get((name, slot))) for slot, kind in slots]
        driven = [(slot, kind, p) for slot, kind, p in driven if p in by_param]
        if cls in RIGID or (cls in POSES and not driven):
            if cls in RIGID:
                fixed.append({'step': name, 'class': cls, 'parts': sorted(parts), 'parent_ids': s['parent_ids']})
            continue
        if not driven:
            held.append({'step': name, 'class': cls, 'parts': sorted(parts),
                         'why': 'its ' + ' and '.join(slot for slot, _ in slots) + ' is not a parameter: nothing drives it, so it is held where it is'})
            fixed.append({'step': name, 'class': cls, 'parts': sorted(parts), 'parent_ids': s['parent_ids']})
            continue
        key0 = min(parts, key=lambda k: parts[k])
        chain = chains[key0]
        depth = parts[key0]
        line = _motion(chain[depth], cls)
        after = _after(chain[:depth])
        if line is None or after is None:
            held.append({'step': name, 'class': cls, 'parts': sorted(parts), 'why': 'its move could not be read as a turn or a slide'})
            continue
        point = after[:3, :3] @ line[0] + after[:3, 3]
        axis = after[:3, :3] @ line[1]
        axis = axis / np.linalg.norm(axis)
        inputs = row.get('inputs') or {}
        for slot, kind, pname in driven:
            p = by_param[pname]
            bound.add(pname)
            unit = 'deg' if kind == 'hinge' else 'm'
            to_si = math.radians if unit == 'deg' else float
            default = float(p.get('default_value') or 0.0)
            low = to_si(float(p['minimum']) - default) if p.get('minimum') is not None else None
            high = to_si(float(p['maximum']) - default) if p.get('maximum') is not None else None
            value = inputs.get(slot)
            lo_key, hi_key = (slot + 'Min', slot + 'Max')
            if isinstance(value, (int, float)):   # the step's own stops, from where it is now
                if isinstance(inputs.get(lo_key), (int, float)):
                    stop = float(inputs[lo_key]) - float(value)
                    low = stop if low is None else max(low, stop)
                if isinstance(inputs.get(hi_key), (int, float)):
                    stop = float(inputs[hi_key]) - float(value)
                    high = stop if high is None else min(high, stop)
            if pname in by_step:   # another step driven by the same parameter (cable ends posed with the fold)
                main = by_step[pname]
                same = main['type'] == kind and abs(abs(float(np.dot(main['axis'], axis))) - 1) < SAME_AXIS and (
                    kind == 'slide' or np.linalg.norm(np.cross(np.asarray(main['pos']) - point, main['axis'])) < 1e-6)
                if same and float(np.dot(main['axis'], axis)) > 0:
                    main['parts'] = sorted(set(main['parts']) | set(parts))
                    main['steps'].append(name)
                elif kind == 'slide' and main['type'] == 'slide':
                    # the same parameter slides another part another way (the second finger of a gripper opens the other way): it rides on
                    # the first slide, moving by the difference of the two slides for each unit of the parameter
                    rel = np.asarray(axis, float) - np.asarray(main['axis'], float)
                    amount = float(np.linalg.norm(rel))
                    centre = np.vstack([np.asarray(meshes[k]['vertices'], float).reshape(-1, 3) for k in parts]).mean(axis=0)
                    main['riders'].append({'parts': sorted(parts), 'type': 'slide', 'axis': _snap(rel / amount), 'pos': _snap(centre), 'ratio': amount})
                    main['parts'] = sorted(set(main['parts']) | set(parts))
                    main['steps'].append(name)
                else:
                    held.append({'step': name, 'class': cls, 'parts': sorted(parts),
                                 'why': f'{pname} also drives {main["step"]} about another axis: one parameter driving two joints is not simulated yet'})
                continue
            pos = point if kind == 'hinge' else np.vstack([np.asarray(meshes[k]['vertices'], float).reshape(-1, 3) for k in parts]).mean(axis=0)
            joint = {'parameter': pname, 'id': p['id'], 'unit': unit, 'default': default, 'type': kind, 'axis': _snap(axis), 'pos': _snap(pos),
                     'ratio': 1.0, 'range': [low, high], 'parts': sorted(parts), 'riders': [],
                     'source': 'joint step', 'step': name, 'class': cls, 'steps': [name], 'depth': depth}
            joints.append(joint)
            by_step[pname] = joint
    # base first, as nudging gave them and as MuJoCo applies the joints of one body: a step applied later in the model (nearer the top of a
    # part's layers) is nearer the base. Steps at the same depth keep the order the model declares their parameters in.
    order = {name: n for n, name in enumerate(by_param)}
    joints.sort(key=lambda j: (j.pop('depth'), order.get(j['parameter'], len(order))))
    # what each rigid step is fixed to: the step that made its parent solid, or the ground
    names = {s['step'] for s in steps}
    for f in fixed:
        parent = next((produced[g] for g in f.pop('parent_ids') if produced.get(g) in names), None)
        f['parent'] = parent
        f['source'] = 'joint step'
    return {'joints': joints, 'fixed': fixed, 'held': held, 'bound': bound, 'steps': len(steps)}


def welded(meshes):
    """[(bead, part, part)]: the ids of each weld bead laid where two parts touch, and of those two parts. A bead keeps how both were built
    (its `build` names them), so it is known without measuring, wherever the weld line, WeldAtContact or a project's own weld class laid it. A bead
    moved later together with its parts carries the same moves on top."""
    import json
    beads = []
    for key, mesh in meshes.items():
        build, moves = mesh.get('build'), []
        while isinstance(build, dict) and build.get('op') == 'transform':
            moves.append(build)
            build = build.get('base')
        if isinstance(build, dict) and build.get('op') == 'contact_weld':
            beads.append((key, build, moves))
    if not beads:
        return []
    said = lambda build: json.dumps(build, sort_keys=True, default=str)
    where = {}
    for key, mesh in meshes.items():
        build, moves = mesh.get('build'), []
        while isinstance(build, dict):      # as the part stood before each of its last moves
            where.setdefault((said(build), tuple(signature(move) for move in moves)), key)
            if build.get('op') != 'transform':
                break
            moves.append(build)
            build = build.get('base')
    found = []
    for key, build, moves in beads:
        after = tuple(signature(move) for move in moves)
        ends = [where.get((said(build.get(end)), after)) for end in ('a', 'b')]
        if any(ends):
            found.append((key, *ends))
    return found


def attach_welds(joints, meshes):
    """The beads move with the parts they join: a bead goes to every joint that moves both its parts, or the only one of them that is in the model.
    [(joint, bead, moved part, part that stays)] for the welds a joint would tear: those beads stay with the part that stays."""
    torn, pairs = [], welded(meshes) if joints else []
    for joint in joints:
        parts = set(joint['parts'])
        for bead, a, b in pairs:
            ends = [end for end in (a, b) if end]
            on = [end for end in ends if end in parts]
            if len(on) == len(ends):
                parts.add(bead)
            elif on:
                torn.append((joint, bead, on[0], next(end for end in ends if end not in parts)))
        joint['parts'] = sorted(parts)
        for rider in joint.get('riders') or []:
            mine = set(rider['parts'])
            rider['parts'] = sorted(mine | {bead for bead, a, b in pairs if bead in parts and all(end in mine for end in (a, b) if end)})
    return torn


def torn_notes(torn, meshes):
    """What a run says about them, one line for each pair of parts: rows for `held`."""
    name = lambda key: str(meshes[key].get('label') or key)
    rows = {}
    for joint, _, moved, stays in torn:
        rows.setdefault((joint['parameter'], moved, stays), {'step': joint.get('step') or joint['parameter'], 'class': 'WeldJoint', 'parts': sorted((moved, stays)),
                        'why': f"{name(moved)} is welded to {name(stays)}, but {joint['parameter']} moves only {name(moved)}: fix the two together, or take the weld away"})
    return list(rows.values())


def attach_fixed(joints, fixed):
    """A part fixed to a moving part rides on it: add the fixed parts to every joint that moves their parent, through chains of fixed steps."""
    parts_of = {f['step']: set(f['parts']) for f in fixed}
    changed = True
    while changed:
        changed = False
        for f in fixed:
            if not f.get('parent'):
                continue
            parent_parts = parts_of.get(f['parent'])
            if parent_parts is None:   # fixed to a joint step's part
                parent_parts = next((set(j['parts']) for j in joints if f['parent'] in j.get('steps', [])), set())
            for j in joints:
                if parent_parts and parent_parts <= set(j['parts']) and not set(f['parts']) <= set(j['parts']):
                    j['parts'] = sorted(set(j['parts']) | set(f['parts']))
                    changed = True
    return joints
