"""Stage 5 of the pipeline (docs/harness/23 section 6): the assembly, from its pieces and their interfaces (interfaces.py).

1. **Solve.** The first piece stays where it is. Every other piece is placed by page 22's resolver (relations.py) from its interfaces to
   pieces already placed: "bracket.bottom against plate.top" is resolved exactly as inside a part, with each placed piece a named box.
   A piece that no interface reaches is a question, not a silent float.
2. **Interface features.** A bolt or pin interface makes a hole through both pieces on one axis, at the middle of the faces' contact,
   clearance size for the ISO size (ISO 273 medium); a bolt also gets an ISO 4017 bolt and an ISO 4032 nut whose length reaches through.
   A weld interface records a fillet weld (WeldAtContact) between the two pieces; nothing is fused (decided by the user: a weldment is
   an assembly).
3. **Write** the assembly's MT: each piece's class as a component, its holes cut in its own frame, then a MateSolid that puts the face
   its main relation names onto the place the resolver found. The relations are kept beside it as a comment and in the record.
4. **Check** (`check`): the built pieces are where the solve put them (the mates did what was computed), and no two pieces overlap.

    solve(found, rows, parts)                 {'placed': {id: {...}}, 'order', 'issues', 'questions'}
    features(placed, rows)                     {'holes': [...], 'bolts': [...], 'welds': [...]}
    write(name, found, parts, solved, made)    the assembly's MT source
    check(root, source_path, source, solved)   {'ok', 'boxes', 'moved', 'clashes', 'issues'} (builds it on the kernel)

`parts`: {piece id: {'class': qualified name, 'output': its Solid output (default solid), 'box': [x0, y0, z0, x1, y1, z1] in mm in
the class's own frame}}. A copy (leg_2) uses its node's entry (leg) when it has none of its own.
"""
from __future__ import annotations

import math

from mtstudio.harness import relations
from mtstudio.harness.interfaces import FACE_RELATIONS, FITS, INVERSE

CLEARANCE_MM = {'M3': 3.4, 'M4': 4.5, 'M5': 5.5, 'M6': 6.6, 'M8': 9.0, 'M10': 11.0, 'M12': 13.5}   # ISO 273, medium
NOMINAL_MM = {'M3': 3, 'M4': 4, 'M5': 5, 'M6': 6, 'M8': 8, 'M10': 10, 'M12': 12}
BOLT_LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 180, 200)
CLASH_MM = 0.01        # two boxes that share more than this along every axis overlap
HOLE_PAST_MM = 1.0     # a hole runs this far past both faces it crosses


def _part(parts: dict, piece: dict) -> dict:
    return parts.get(piece['id']) or parts.get(piece['node']) or {}


def _from(row: dict, me: str) -> list[dict]:
    """One interface as relations of piece `me` (it may be a or b) to the other, in the resolver's words."""
    mine_is_a = row['a'] == me
    other = row['b'] if mine_is_a else row['a']
    kind = row['relation'] if mine_is_a else INVERSE[row['relation']]
    if kind in FACE_RELATIONS:
        mine, theirs = (row['a_face'], row['b_face']) if mine_is_a else (row['b_face'], row['a_face'])
        return [{'relation': kind, 'mine': mine, 'to': f'{other}.{theirs}', 'mm': row['mm'], 'interface': row}]
    if kind == 'centred':
        return [{'relation': 'centred', 'mine': row['a_face'], 'to': other, 'interface': row}]
    # coaxial between two pieces: their middles agree across the axis
    return [{'relation': 'centred', 'mine': axis, 'to': other, 'interface': row} for axis in 'xyz' if axis != row['a_face']]


def solve(found: list[dict], rows: list[dict], parts: dict) -> dict:
    ids = [piece['id'] for piece in found]
    placed, order, issues, questions = {}, [], [], []
    if not found:
        return {'placed': placed, 'order': order, 'issues': ['no pieces'], 'questions': []}
    for piece in found:
        if not _part(parts, piece).get('box'):
            issues.append(f"{piece['id']}: no box to place (not built yet)")
    first = found[0]
    box = _part(parts, first).get('box')
    if box:
        placed[first['id']] = {'box': list(box), 'shift': [0.0, 0.0, 0.0], 'relations': [], 'ground': True}
        order.append(first['id'])
    progress = True
    while progress:
        progress = False
        for piece in found:
            me = piece['id']
            own = _part(parts, piece).get('box')
            if me in placed or not own:
                continue
            mine = [row for row in rows if me in (row['a'], row['b']) and placed.get(row['b'] if row['a'] == me else row['a'])]
            if not mine:
                continue
            said = [relation for row in mine for relation in _from(row, me)]
            refs = relations.references(boxes={other: where['box'] for other, where in placed.items() if where})
            size = [own[3 + axis] - own[axis] for axis in range(3)]
            partner = placed[said[0]['to'].split('.')[0]]['box']
            try:
                done = relations.resolve(size, [{key: value for key, value in relation.items() if key != 'interface'} for relation in said],
                                         refs, part_box=partner)
            except relations.Unresolved as problem:
                for asked in problem.questions:
                    questions.append({'about': me, 'words': f"{piece['name']}: {asked['question']}", 'options': asked['options']})
                placed[me] = None   # tried: not placed, not tried again this solve
                continue
            shift = [round(done['box'][axis] - own[axis], 6) for axis in range(3)]
            placed[me] = {'box': done['box'], 'shift': shift, 'relations': said, 'notes': done['notes']}
            issues += [f'{me}: {note}' for note in done['notes']]
            order.append(me)
            progress = True
    placed = {key: value for key, value in placed.items() if value}
    for piece in found:
        if piece['id'] not in placed and _part(parts, piece).get('box') and not any(q['about'] == piece['id'] for q in questions):
            questions.append({'about': piece['id'], 'words': f"The {piece['name']} is not connected to anything placed. What does it stand on?",
                              'options': [i for i in ids if i in placed][:4]})
    fits = sorted({tuple(sorted((row['a'], row['b']))) for row in rows if row.get('joint') in FITS})   # pairs meant to overlap
    return {'placed': placed, 'order': order, 'issues': issues, 'questions': questions, 'fits': [list(pair) for pair in fits]}


def _face(box, side: str) -> tuple[int, float, list, list]:
    axis, way = relations.SIDES[side]
    return axis, box[axis + 3] if way > 0 else box[axis], [box[i] for i in range(3)], [box[i + 3] for i in range(3)]


def _bolt_length(grip: float, size: str) -> float:
    need = grip + 0.8 * NOMINAL_MM[size] + 2.0          # through both pieces, the nut, and two threads past it
    return float(next((length for length in BOLT_LENGTHS if length >= need), BOLT_LENGTHS[-1]))


def features(solved: dict, rows: list[dict]) -> dict:
    """The holes, bolts and welds the interfaces demand, from the solved boxes: one per joined pair, on its face-to-face relation."""
    placed = solved['placed']
    holes, bolts, welds, done = [], [], [], set()
    for row in rows:
        pair = frozenset((row['a'], row['b']))
        if pair in done or row['a'] not in placed or row['b'] not in placed:
            continue
        if row['joint'] == 'weld':
            done.add(pair)
            welds.append({'a': row['a'], 'b': row['b']})
            continue
        if row['joint'] not in ('bolt', 'pin') or row['relation'] != 'against' or not row['size']:
            continue
        done.add(pair)
        a, b = placed[row['a']]['box'], placed[row['b']]['box']
        axis, at, _, _ = _face(a, row['a_face'])
        across = [i for i in range(3) if i != axis]
        low = [max(a[i], b[i]) for i in across]
        high = [min(a[i + 3], b[i + 3]) for i in across]
        if any(h - l < CLEARANCE_MM[row['size']] for l, h in zip(low, high)):
            solved['issues'].append(f"{row['a']}-{row['b']}: the faces touch over less than a {row['size']} hole: no hole made")
            continue
        centre = [0.0, 0.0, 0.0]
        for i, l, h in zip(across, low, high):
            centre[i] = round((l + h) / 2, 6)
        diameter = CLEARANCE_MM[row['size']]
        for piece, box in ((row['a'], a), (row['b'], b)):
            start = list(centre)
            start[axis] = box[axis] - HOLE_PAST_MM
            holes.append({'piece': piece, 'axis': 'xyz'[axis], 'diameter': diameter, 'base': start,
                          'height': box[axis + 3] - box[axis] + 2 * HOLE_PAST_MM})
        if row['joint'] == 'bolt':
            way = relations.SIDES[row['a_face']][1]          # from a's far face, through a and then b
            head = list(centre)
            head[axis] = a[axis + 3] if way < 0 else a[axis]
            grip = (a[axis + 3] - a[axis]) + (b[axis + 3] - b[axis])
            tail = list(centre)
            tail[axis] = b[axis] if way < 0 else b[axis + 3]
            bolts.append({'a': row['a'], 'b': row['b'], 'size': row['size'], 'length': _bolt_length(grip, row['size']), 'head': head,
                          'tail': tail, 'direction': [(way if i == axis else 0) for i in range(3)]})   # toward a's contact face: into b
    return {'holes': holes, 'bolts': bolts, 'welds': welds}


def _mm(value: float) -> str:
    return f'{round(value, 6):g} mm'


def _point(lines: list, name: str, at) -> str:
    lines.append(f'    module Geometry.Points.PointXYZ {name};')
    lines += [f'    {name}.{axis} = {_mm(at[i])};' for i, axis in enumerate('xyz')]
    return f'{name}.point'


def _main_face(placed: dict) -> tuple[str, list]:
    """The face the mate names: the first face relation's own face, else the bottom; with its outward normal."""
    for relation in placed['relations']:
        if relation['mine'] in relations.SIDES:
            side = relation['mine']
            break
    else:
        side = 'bottom'
    axis, way = relations.SIDES[side]
    return side, [way if i == axis else 0 for i in range(3)]


def _centre(box, side: str) -> list:
    axis, at, low, high = _face(box, side)
    middle = [(low[i] + high[i]) / 2 for i in range(3)]
    middle[axis] = at
    return middle


def write(name: str, found: list[dict], parts: dict, solved: dict, made: dict, summary: str = '') -> str:
    placed = solved['placed']
    lines = [f'MT {name} {{', '  descriptor { version "0.1"; usage Instance; }',
             f'  naturalLanguage {{ summary "{(summary or "An assembly placed by its interfaces (docs/harness/23 stage 5).").replace(chr(34), chr(39))}"; }}',
             '  methodSignature {']
    lines += [f'    output Solid {piece["id"]} source algorithm.m_{piece["id"]}.solid;' for piece in found if piece['id'] in placed]
    if made['bolts'] or made['welds']:
        lines.append('    output List<Solid> hardware source algorithm.hardware;')
    lines += ['  }', '  algorithm {']
    if made['bolts'] or made['welds']:
        lines.append('    let List<Solid> hardware = [];')
    for piece in found:
        me = piece['id']
        if me not in placed:
            continue
        info, where = _part(parts, piece), placed[me]
        lines.append(f'    // {piece["name"]}' + (': ' + relations.comment(where['relations'])[len('// '):] if where['relations'] else ': the first piece, where it is'))
        lines.append(f'    module {info["class"]} c_{me};')
        lines += [f'    c_{me}.{param} = {_mm(value)};' for param, value in (info.get('set') or {}).items()]   # a size changed later (tree_change)
        solid = f'c_{me}.{info.get("output") or "solid"}'
        for number, hole in enumerate(row for row in made['holes'] if row['piece'] == me):
            local = [hole['base'][i] - where['shift'][i] for i in range(3)]
            base = _point(lines, f'hb_{me}_{number}', local)
            lines += [f'    module Geometry.Solids.CylinderAt hc_{me}_{number};', f'    hc_{me}_{number}.base = {base};',
                      f'    hc_{me}_{number}.direction = "{hole["axis"].upper()}";', f'    hc_{me}_{number}.height = {_mm(hole["height"])};',
                      f'    hc_{me}_{number}.diameter = {_mm(hole["diameter"])};',
                      f'    module Geometry.Boolean.BooleanDifference h_{me}_{number};', f'    h_{me}_{number}.target = {solid};',
                      f'    h_{me}_{number}.tool = hc_{me}_{number}.solid;']
            solid = f'h_{me}_{number}.solid'
        side, normal = _main_face(where)
        own = info['box']
        source_point = _point(lines, f'mf_{me}', _centre(own, side))
        target_point = _point(lines, f'mt_{me}', _centre(where['box'], side))
        lines += [f'    module Geometry.Assembly.MateSolid m_{me};', f'    m_{me}.solid = {solid};', f'    m_{me}.fromPoint = {source_point};',
                  *[f'    m_{me}.fromN{axis} = {normal[i]};' for i, axis in enumerate('xyz')], f'    m_{me}.toPoint = {target_point};',
                  *[f'    m_{me}.toN{axis} = {normal[i]};' for i, axis in enumerate('xyz')]]
    for number, bolt in enumerate(made['bolts']):
        end = [bolt['head'][i] + bolt['direction'][i] * bolt['length'] for i in range(3)]
        start = _point(lines, f'bs_{number}', bolt['head'])
        stop = _point(lines, f'be_{number}', end)
        nut_end = [bolt['tail'][i] + bolt['direction'][i] * 10 for i in range(3)]
        nut_start = _point(lines, f'ns_{number}', bolt['tail'])
        nut_stop = _point(lines, f'ne_{number}', nut_end)
        lines += [f'    // {bolt["size"]} x {bolt["length"]:g} bolt joining {bolt["a"]} and {bolt["b"]}, with its nut',
                  f'    module Geometry.Curves.TwoPointLine ba_{number};', f'    ba_{number}.startPoint = {start};', f'    ba_{number}.endPoint = {stop};',
                  f'    module Geometry.Hardware.IsoHexBolt bolt_{number};', f'    bolt_{number}.size = "{bolt["size"]}";',
                  f'    bolt_{number}.length = {_mm(bolt["length"])};', f'    bolt_{number}.axis = ba_{number}.line;',
                  f'    append bolt_{number}.solid to hardware;',
                  f'    module Geometry.Curves.TwoPointLine na_{number};', f'    na_{number}.startPoint = {nut_start};', f'    na_{number}.endPoint = {nut_stop};',
                  f'    module Geometry.Hardware.IsoNut nut_{number};', f'    nut_{number}.size = "{bolt["size"]}";', f'    nut_{number}.axis = na_{number}.line;',
                  f'    append nut_{number}.solid to hardware;']
    for number, weld in enumerate(made['welds']):
        lines += [f'    // weld between {weld["a"]} and {weld["b"]}: recorded, the parts stay apart', f'    module Geometry.Weldments.WeldAtContact weld_{number};',
                  f'    weld_{number}.solidA = m_{weld["a"]}.solid;', f'    weld_{number}.solidB = m_{weld["b"]}.solid;',
                  f'    for each bead in weld_{number}.beads {{ append bead to hardware; }}']
    lines += ['  }', '}', '']
    return '\n'.join(lines)


def clashes(placed: dict, fits=()) -> list[tuple[str, str, float]]:
    """Pairs of pieces whose boxes overlap along all three axes (by more than CLASH_MM), with the overlap volume in mm³. A pair in
    `fits` (a slide or press joint: a cap over a pen) overlaps on purpose and is left out."""
    out, ids = [], list(placed)
    meant = {frozenset(pair) for pair in fits}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if frozenset((a, b)) in meant:
                continue
            p, q = placed[a]['box'], placed[b]['box']
            share = [min(p[k + 3], q[k + 3]) - max(p[k], q[k]) for k in range(3)]
            if all(value > CLASH_MM for value in share):
                out.append((a, b, round(math.prod(share), 3)))
    return out


def _solids_overlap(first, second) -> bool:
    """Whether two built pieces share material, not just box space: a refill inside a hollow body shares its box but no volume.
    Unbuilt pieces (nothing to measure) and a failed boolean count as overlapping, so a clash is never passed unmeasured."""
    if not first or not second:
        return True
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.geometry_analysis import TOLERANCE_VOLUME, _has_solid
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.harness.part_grade import _volume
    for a in first:
        for b in second:
            common = tuned_boolean(BRepAlgoAPI_Common, a, b)
            if not common.IsDone():
                return True
            shape = common.Shape()
            if not shape.IsNull() and _has_solid(shape) and _volume(shape) > TOLERANCE_VOLUME:
                return True
    return False


def check(root, source_path: str, source: str, solved: dict, tolerance_mm: float = 0.05) -> dict:
    """Build the assembly on the kernel and compare: every piece's box where the solve put it, and no two pieces share material (boxes
    that overlap are measured on the solids: a refill in a hollow body, a bolt in its holes, is not a clash)."""
    from mtstudio.harness.part_grade import _box
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    result = evaluate_library_workspace(root, {'source_path': source_path, 'source': source})
    meshes = (result.get('wireframe') or {}).get('meshes', [])
    shapes, _ = _shapes(meshes)
    by_output: dict = {}
    for mesh, shape in shapes:
        label = str(mesh.get('output') or mesh.get('label') or '')
        by_output.setdefault(label, []).append(shape)
    boxes, moved, issues, solids = {}, [], [], {}
    for piece, where in solved['placed'].items():
        found = by_output.get(piece) or [shape for label, group in by_output.items() if label.split('.')[0] == piece for shape in group]
        solids[piece] = found
        if not found:
            issues.append(f'{piece}: not built')
            continue
        box = [value * 1000 for value in _box(found)]
        boxes[piece] = [round(value, 3) for value in box]
        off = max(abs(box[i] - where['box'][i]) for i in range(6))
        if off > tolerance_mm:
            moved.append((piece, round(off, 3)))
    warnings = [str(row) for row in result.get('warnings', []) if 'error' in str(row).lower() or str(row).startswith('Not built')]
    found_clashes = [row for row in clashes(solved['placed'], solved.get('fits') or ()) if _solids_overlap(solids.get(row[0]), solids.get(row[1]))]
    ok = not issues and not moved and not found_clashes and not warnings
    return {'ok': ok, 'boxes': boxes, 'moved': moved, 'clashes': found_clashes, 'issues': issues + warnings[:5],
            'labels': sorted(by_output)}
