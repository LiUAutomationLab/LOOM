"""Assembly checks as evaluators: what floats, which joints have no weld, which faces lie flush.

Asked for by the folding-scooter workspace (docs/harness/needs/scooter-weldments.md), who had written the first two as tests of one model.
Here they are generic, so any model can be measured and an agent can see the effect of an edit.

  assembly.connected   parts that touch nothing, and parts held by one neighbour only (contact within a tolerance)
  assembly.order       whether the parts can be put together along straight ways, and in what order (assembly_order.py)
  weld.coverage        pairs of welded parts (members of a frame, plates a bead joins) that touch with no weld bead touching both
  faces.coplanar       pairs of parts with a flat face each lying in one plane, facing the same way, overlapping: they flicker when drawn

They are geometric rules, not a strength or fit analysis: a part that touches may still not be fixed, and a clean result is not a proof.
Importing this module registers them.
"""
from __future__ import annotations

import re
import time

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, finding, measurement, register, solid_at, symbol_at

NAME_LIMIT = 6


def _names(mesh, index):
    return str(mesh.get('label') or mesh.get('id') or f'part{index}')


def _neighbours(context, tolerance, seconds=120.0):
    seconds = max(1.0, min(float(seconds), 90.0))   # an agent names this number: it cannot ask for longer than a run's turn can bear
    """{part: set of parts within tolerance or overlapping}, over every part, groups included. Shared by the checks that need contact."""
    def build():
        parts, skipped = context.parts()
        if not parts:
            raise NotApplicable('The model produced no solids to measure.')
        try:
            from mtstudio.kernel.true_distance import distance as true_distance
            from mtstudio.kernel.geometry_analysis import _boxes_overlap
            from mtstudio.kernel.geometry_contact import holds, skins_within
        except ImportError as error:
            raise Unavailable(f'Open CASCADE is not available in this Python: {error}') from error
        margin = max(float(tolerance), 0.0)
        labels = [_names(mesh, index) for index, (mesh, _) in enumerate(parts)]
        order = sorted(range(len(parts)), key=lambda index: parts[index][0]['bounds'][0])
        candidates = []
        for position, i in enumerate(order):
            first = parts[i][0]['bounds']
            for j in order[position + 1:]:
                second = parts[j][0]['bounds']
                if second[0] - margin > first[3]:
                    break
                if _boxes_overlap(first, second, margin):
                    candidates.append((i, j))
        touching = {label: set() for label in labels}
        skin = max(min(margin / 20, 0.0005), 0.00002)      # how far a mesh may stand off its part
        copies = {}

        def meshed(index):
            if index not in copies:
                from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
                from mtstudio.kernel.kernel_options import triangulate
                copies[index] = BRepBuilderAPI_Copy(parts[index][1], True, False).Shape()
                triangulate(copies[index], skin, 0.2)
            return copies[index]

        def meet(i, j) -> bool:
            """On the meshes where they settle it, each up to twice `skin` off; only what is left is measured exactly, which took 86 s for one pair of a watch."""
            far = skins_within(meshed(i), meshed(j), margin + 4 * skin)
            if far is False:
                return holds(parts[i][1], parts[j][1]) or holds(parts[j][1], parts[i][1])
            if margin > 4 * skin and skins_within(meshed(i), meshed(j), margin - 4 * skin):
                return True
            distance = true_distance(parts[i][1], parts[j][1])
            return distance.IsDone() and distance.Value() <= margin
        started = time.monotonic()
        for done, (i, j) in enumerate(candidates):
            if time.monotonic() - started > seconds:
                raise Unavailable(f'Contact between {len(candidates)} pairs of parts could not be measured in {seconds:g} s (stopped after {done}). '
                                  'Without every pair a part could look as if it floats, so no number is given; raise seconds.')
            if meet(i, j):
                touching[labels[i]].add(labels[j])
                touching[labels[j]].add(labels[i])
        return parts, labels, touching, list(skipped or [])
    return context.memo(('neighbours', float(tolerance), float(seconds)), build)


def _places(parts, labels):
    """label -> where that solid is, for findings."""
    return {label: solid_at(label, mesh.get('id')) for label, (mesh, _) in zip(labels, parts)}


def components(touching: dict) -> list[list[str]]:
    seen, groups = set(), []
    for start in touching:
        if start in seen:
            continue
        group, stack = [], [start]
        seen.add(start)
        while stack:
            current = stack.pop()
            group.append(current)
            for other in touching[current]:
                if other not in seen:
                    seen.add(other)
                    stack.append(other)
        groups.append(group)
    return sorted(groups, key=len, reverse=True)


def uncovered_joints(touching: dict, members: set, beads: set) -> list[tuple]:
    """Member pairs that touch with no bead touching both of them."""
    out = []
    for first in sorted(members):
        for second in sorted(touching[first] & members):
            if first < second and not (touching[first] & touching[second] & beads):
                out.append((first, second))
    return out


def welded_parts(touching: dict, beads: set, bought: set) -> set:
    """The parts that a bead joins to another part: plates, ribs and sleeves, which have no Stock profile. A bead along one part alone joins nothing."""
    out = set()
    for bead in beads:
        joined = touching[bead] - beads - bought
        if len(joined) > 1:
            out |= joined
    return out


def _connected(context, tolerance, seconds):
    parts, labels, touching, skipped = _neighbours(context, tolerance, seconds)
    truncated = False
    groups = components(touching)
    floating = [label for group in groups[1:] for label in group]
    dangling = [label for label in labels if len(touching[label]) == 1 and label not in floating]
    shown = lambda names: ', '.join(names[:NAME_LIMIT]) + (f' and {len(names) - NAME_LIMIT} more' if len(names) > NAME_LIMIT else '')
    cut = (f' {len(skipped)} solid(s) could not be rebuilt as exact shapes and are not considered: {", ".join(map(str, skipped[:4]))}.' if skipped else '')
    place = _places(parts, labels)
    return [measurement('parts', len(labels), 'count'), measurement('components', len(groups), 'count', note=f'Groups of parts that touch each other within {tolerance * 1000:g} mm.'),
            measurement('floating_parts', len(floating), 'count', note=(shown(floating) + ' touch nothing in the main assembly.' if floating else 'Every part is in the main assembly.') + cut,
                        findings=[finding(label, 'touches nothing in the main assembly', place[label]) for label in floating]),
            measurement('dangling_parts', len(dangling), 'count', note=(shown(dangling) + ' are held by one neighbour only.') if dangling else '',
                        findings=[finding(label, 'is held by one neighbour only', place[label]) for label in dangling])]


def _order(context, seconds):
    from mtstudio.harness import assembly_order, part_overlaps
    parts, skipped = context.parts()
    groups = {}
    for mesh, _ in parts:
        groups.setdefault(part_overlaps._step(mesh), []).append(mesh)
    if len(groups) < 2:
        raise NotApplicable('There is one part: nothing to put together.')
    if len(groups) > assembly_order.MOST:
        raise NotApplicable(f'{len(groups)} parts are more than the {assembly_order.MOST} this looks at in one go: measure a subassembly.')
    found = assembly_order.plan(groups, seconds=min(max(float(seconds), 1.0), 90.0))
    if not found['done']:
        raise Unavailable(f'The order of {len(groups)} parts was not worked out in {seconds:g} s; raise seconds or measure a subassembly.')
    cut = f' {len(skipped)} solid(s) could not be rebuilt as exact shapes and are not considered.' if skipped else ''
    place = {name: solid_at(name, meshes[0].get('id')) for name, meshes in groups.items()}
    return [measurement('parts', len(groups), 'count'),
            measurement('no_straight_way', len(found['stuck']), 'count', note=assembly_order.held_text(found) + cut,
                        findings=[finding(name, f'no straight way in past {", ".join(held[:4])}', place[name]) for name, held in found['stuck'].items()]),
            measurement('steps', len(found['steps']), 'count', note=assembly_order.order_text(found))]


def _is_bead(mesh):
    """A weld bead by what it is (a weld operation or a Weld size), not by a module that happens to be called weldFrame."""
    return (mesh.get('build') or {}).get('op') in {'weld', 'contact_weld'} or 'Weld size' in (mesh.get('properties') or {})


def _weld_coverage(context, tolerance, seconds):
    parts, labels, touching, skipped = _neighbours(context, tolerance, seconds)
    place = _places(parts, labels)
    members = {labels[index] for index, (mesh, _) in enumerate(parts) if (mesh.get('properties') or {}).get('Stock') and not _is_bead(mesh)}
    beads = {labels[index] for index, (mesh, _) in enumerate(parts) if _is_bead(mesh)}
    bought = {labels[index] for index, (mesh, _) in enumerate(parts) if (mesh.get('properties') or {}).get('Standard') and not (mesh.get('properties') or {}).get('Stock')}
    members |= welded_parts(touching, beads, bought)
    if len(members) < 2:
        raise NotApplicable('The model has fewer than two weldment members (solids with a Stock profile) and no weld bead that joins two parts, so there are no joints to check.')
    joints = sorted({tuple(sorted((a, b))) for a in members for b in touching[a] & members})
    missing = uncovered_joints(touching, members, beads)
    names = '; '.join(f'{a} x {b}' for a, b in missing[:NAME_LIMIT]) + (f' and {len(missing) - NAME_LIMIT} more' if len(missing) > NAME_LIMIT else '')
    return [measurement('joints', len(joints), 'count', note=f'Pairs of welded parts that touch within {tolerance * 1000:g} mm.'), measurement('welded_joints', len(joints) - len(missing), 'count'),
            measurement('unwelded_joints', len(missing), 'count', note=(names + ' touch with no bead touching both; they may be joined another way (a plate, a bolt, a hinge).') if names else 'Every touching pair of welded parts has a bead touching both.',
                        findings=[finding(f'{a} x {b}', 'touch with no weld bead touching both', place[a], place[b]) for a, b in missing]), measurement('weld_beads', len(beads), 'count')]


def _planar_faces(shape):
    from mtstudio.kernel import geometry_contact_weld as cw
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    out = []
    for face in cw._faces(shape):
        plane = cw._plane_of(face)
        if plane is None:
            continue
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(face, box, False, False)
        out.append({'face': face, 'point': plane[0], 'normal': plane[1], 'box': bbox_limits(box)})
    return out


def _boxes_touch(a, b, margin):
    return all(a[i] - margin <= b[i + 3] and b[i] - margin <= a[i + 3] for i in range(3))


def _coplanar(context, tolerance_mm, min_area_mm2):
    parts, _ = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    try:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
        from mtstudio.kernel.kernel_options import tuned_boolean
        from mtstudio.kernel import geometry_contact_weld as cw
    except ImportError as error:
        raise Unavailable(f'Open CASCADE is not available in this Python: {error}') from error
    labels = [_names(mesh, index) for index, (mesh, _) in enumerate(parts)]
    place = _places(parts, labels)
    tolerance, min_area = float(tolerance_mm) / 1000.0, float(min_area_mm2) * 1e-6
    buckets: dict = {}
    for index, (_, shape) in enumerate(parts):
        for face in _planar_faces(shape):
            key = tuple(round(value, 2) + 0.0 for value in face['normal'])
            buckets.setdefault(key, []).append((index, cw._dot(face['normal'], face['point']), face))
    found, started, checked, truncated = [], time.monotonic(), 0, False
    steps = [-0.01, 0.0, 0.01]
    for key, own in buckets.items():
        neighbours = [other for other in {tuple(round(key[axis] + dx, 2) + 0.0 for axis, dx in enumerate(delta)) for delta in ((a, b, c) for a in steps for b in steps for c in steps)} if other != key and other > key and other in buckets]
        rows = [(row, True) for row in own] + [(row, False) for other in neighbours for row in buckets[other]]   # a normal just over a rounding boundary lands in the next bucket: its faces are compared too
        rows.sort(key=lambda item: item[0][1])
        for position, ((i, offset, first), mine) in enumerate(rows):
            for (j, other_offset, second), also_mine in rows[position + 1:]:
                if other_offset - offset > tolerance:
                    break
                if not (mine or also_mine):
                    continue   # two faces of the neighbouring bucket are compared when that bucket is the one in hand
                if i == j or cw._dot(first['normal'], second['normal']) < 0.99999 or not _boxes_touch(first['box'], second['box'], 0.0):
                    continue
                if checked > 4000 or time.monotonic() - started > 20.0:
                    truncated = True
                    break
                checked += 1
                common = tuned_boolean(BRepAlgoAPI_Common, first['face'], second['face'])
                if common.IsDone() and not common.Shape().IsNull():
                    area = sum(cw._area(face) for face in cw._faces(common.Shape()))
                    if area > min_area:
                        found.append((labels[i], labels[j], area))
            if truncated:
                break
        if truncated:
            break
    if truncated and not found:
        raise Unavailable('The search for flush faces stopped at its limit before it finished, so it cannot say there are none.')
    found.sort(key=lambda row: -row[2])
    names = '; '.join(f'{a} x {b}: {area * 1e6:.3g} mm2' for a, b, area in found[:NAME_LIMIT]) + (f' and {len(found) - NAME_LIMIT} more' if len(found) > NAME_LIMIT else '')
    cut = ' The search stopped at its limit, so there may be more.' if truncated else ''
    return [measurement('coplanar_pairs', len(found), 'count', note=(names + ' lie flush and facing the same way: they flicker when drawn.' if found else 'No two parts have faces flush in one plane.') + cut,
                        findings=[finding(f'{a} x {b}', f'flush faces overlap by {area * 1e6:.3g} mm2', place[a], place[b]) for a, b, area in found]),
            measurement('largest_overlap', max((area for _, _, area in found), default=0.0), 'm2'),
            measurement('faces_compared', checked, 'count', note='Pairs of faces examined. Faces hidden inside the assembly are not told apart from visible ones.')]


def mate_record(root, source: str) -> dict:
    """The assembly's parts and mates (studio/assembly_mates.record) for this source, with each joint's mating facts."""
    from pathlib import Path
    from mtstudio.harness import class_facts
    from mtstudio.studio import assembly_mates
    from mtstudio.studio.studio_commands import _with_outputs, list_modules
    return assembly_mates.record(_with_outputs(Path(root), list_modules(source)), source, class_facts.of)


LOOKS = re.compile(r'\bmodule\s+(Geometry\.Operations\.(AssignMaterial|BodyAppearance|FaceAppearance)\b|(?!Geometry\.)\S+)')   # a part from a library may bring its own


def _look_note(source) -> str:
    """What to tell when an assembly's different parts were given no material and no colour at all, or ''. Never an issue: it holds without."""
    if LOOKS.search(source) or re.search(r'^\s*\w+\.(?:material|colour)\s*=\s*"[^"]', source, re.M):      # also one on a Component
        return ''
    return '. No part has a material or a colour yet, so they all look alike: give each Component a material and a colour (or AssignMaterial and BodyAppearance on a body; skill colours-and-materials)'


def _mates(context):
    """assembly.mates: how the assembly is held together, read from its text (no build): a base part, every other part mated (or made in
    context, or in its hole), and mates onto frames the parts give rather than onto coordinates written in the assembly."""
    from pathlib import Path
    from mtstudio.studio import assembly_mates
    if getattr(context, 'source', None) is not None:
        source = context.source
    else:
        try:
            source = (Path(context.root) / context.source_path).read_text(encoding='utf-8-sig')
        except OSError as error:
            raise NotApplicable(f'The model cannot be read: {error}') from error
    found = mate_record(context.root, source)
    if len(found['components']) < 2:
        raise NotApplicable('Not an assembly: it has fewer than two parts.')
    problems = assembly_mates.findings(found)
    kinds = {}
    for row in problems:
        kinds[row['kind']] = kinds.get(row['kind'], 0) + 1
    states = {}
    for row in found['components']:
        states[row['state']] = states.get(row['state'], 0) + row['count']
    note = ('Every part is held the way an assembly should be: a base, and the rest mated onto frames the parts give.' if not problems else
            '; '.join(f'{count} {kind}' for kind, count in kinds.items()) + ': see each finding for the change to make (skills/assembly-mating).')
    return [measurement('mate_issues', len(problems), 'count', note=note,
                        findings=[finding(row['item'], row['detail'], symbol_at(f"geometry.{row['item']}")) for row in problems]),
            measurement('parts', sum(row['count'] for row in found['components']), 'count',
                        note=', '.join(f'{count} {state}' for state, count in sorted(states.items())) + _look_note(source)),
            measurement('mates', sum(row['count'] for row in found['mates']), 'count',
                        note=', '.join(sorted({f"{row['target']} targets" for row in found['mates']}))),
            measurement('base_parts', len(found['base']), 'count', note=', '.join(found['base']) or 'none')]


def register_assembly():
    register(Evaluator('assembly.mates', 'Assembly mates', 'How the assembly is held together, from its text: a base part, every other part mated (or made in context, or in its hole), and mates onto frames the parts give rather than coordinates written in the assembly.',
                       (Output('mate_issues', 'count', 'number', 'Parts free or placed by coordinates, mates onto typed coordinates, no base'), Output('parts', 'count', 'number', 'Parts, loops counted'),
                        Output('mates', 'count', 'number', 'Mates, loops counted'), Output('base_parts', 'count', 'number', 'Fixed base parts')),
                       _mates, requires=('model',), fidelity=0, cost={'seconds': 1.0, 'money': 0.0}))
    register(Evaluator('assembly.connected', 'Connected assembly', 'Whether every part is held: parts that touch nothing in the main assembly, and parts held by a single neighbour.',
                       (Output('parts', 'count', 'number', 'Parts examined'), Output('components', 'count', 'number', 'Groups of parts that touch'), Output('floating_parts', 'count', 'number', 'Parts outside the main assembly'),
                        Output('dangling_parts', 'count', 'number', 'Parts held by one neighbour only')),
                       _connected, requires=('model', 'solids'), fidelity=0, cost={'seconds': 20.0, 'money': 0.0},
                       args={'tolerance': {'type': 'number', 'default': 0.0005, 'description': 'Contact distance in metres (0.0005 = 0.5 mm)'},
                             'seconds': {'type': 'number', 'default': 120.0, 'description': 'The most time to spend measuring contact'}}))
    register(Evaluator('assembly.order', 'Order of assembly', 'Whether the parts can be put together and in what order: each is taken off along a straight way out, and the order turned round is how they go in. Names the parts no straight way reaches: '
                       'they need a turn, a stretch or a spring, or a part around them in two pieces. Strips thinner than about a fiftieth of a part are not seen.',
                       (Output('parts', 'count', 'number', 'Parts examined'), Output('no_straight_way', 'count', 'number', 'Parts no straight way puts in place'), Output('steps', 'count', 'number', 'Steps, in order')),
                       _order, requires=('model', 'solids'), fidelity=0, cost={'seconds': 25.0, 'money': 0.0},
                       args={'seconds': {'type': 'number', 'default': 60.0, 'description': 'The most time to spend'}}))
    register(Evaluator('weld.coverage', 'Weld coverage', 'Pairs of welded parts (members of a frame, and plates that a bead joins to another part) that touch with no weld bead touching both: the joints that are missing a weld. A part with no Stock profile and no bead at all is not looked at.',
                       (Output('joints', 'count', 'number', 'Touching pairs of welded parts'), Output('welded_joints', 'count', 'number', 'Pairs with a bead touching both'),
                        Output('unwelded_joints', 'count', 'number', 'Pairs with no bead'), Output('weld_beads', 'count', 'number', 'Weld beads in the model')),
                       _weld_coverage, requires=('model', 'solids'), fidelity=0, cost={'seconds': 20.0, 'money': 0.0},
                       args={'tolerance': {'type': 'number', 'default': 0.0005, 'description': 'Contact distance in metres (0.0005 = 0.5 mm)'},
                             'seconds': {'type': 'number', 'default': 120.0, 'description': 'The most time to spend measuring contact'}}))
    register(Evaluator('faces.coplanar', 'Flush faces', 'Pairs of parts with a flat face each in one plane, facing the same way and overlapping, which flicker in the render.',
                       (Output('coplanar_pairs', 'count', 'number', 'Pairs of flush faces'), Output('largest_overlap', 'm2', 'number', 'The largest overlap'), Output('faces_compared', 'count', 'number', 'Face pairs examined')),
                       _coplanar, requires=('model', 'solids'), fidelity=0, cost={'seconds': 20.0, 'money': 0.0},
                       args={'tolerance_mm': {'type': 'number', 'default': 0.05, 'description': 'How far apart two planes may be and still count as one, in mm'},
                             'min_area_mm2': {'type': 'number', 'default': 4.0, 'description': 'The smallest overlap that counts, in mm2'}}))


register_assembly()
