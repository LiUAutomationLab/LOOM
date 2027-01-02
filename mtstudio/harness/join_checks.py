"""The joins of a product plan against the shapes that were made (the watch of 2027-01-02: seven wheels "turned on" a plate that only had holes, six pairs of
gears overlapped at every angle, both hands hit the seconds shaft, and every check said the parts touched).

    of(context, plan, project)      -> [{'kind', 'where', 'detail'}]: what a join says and the shapes do not do
      bearing   "Wheel turns on Plate" needs a round shaft of one inside a round hole of the other, with room to turn
      mesh      two gears that mesh need one module and the centre distance their teeth and profile shifts give
      swing     what turns all the way round, with everything fixed to it, may not hit a part on the way

A join is words, so this reads only the plain ones, and it says what it found, not what to think of it: a reason settles it (build_quality tells it once).
A shape it cannot read says nothing."""
from __future__ import annotations

import hashlib
import math
import re
import time

import numpy as np

SECONDS = 20.0
TURNS = re.compile(r'\b(turn|rotat|spin|roll|revolv|pivot|oscillat|swivel|hing)', re.I)
ALL_ROUND = re.compile(r'\b(turn|rotat|spin|roll|revolv)', re.I)      # a pivot, a hinge and a balance swing part of the way: their whole turn says nothing
FIXED = re.compile(r'^\W*(?:is |are |stays? )?(fix|press|glu|screw|bolt|weld|clip|snap|seat|attach|mount|fasten|rest|clamp|key)', re.I)      # "fixes to pivot" turns nothing
MESHES = re.compile(r'\bmesh', re.I)
LOOSE = re.compile(r'\b(turn|rotat|spin|roll|revolv|pivot|oscillat|swivel|hing|slid|telescop|swing|mov|mesh|engag|pass|enter|locat|guid|clear|around|inside|drive)', re.I)      # a join with one of these does not hold the two together
OFF_AXIS = 0.15e-3      # m: two cylinders whose axes are further apart than this are not one bearing
PLAY = 0.5e-3           # m on the radius: more room than this is no bearing in a small part; a larger one may have a tenth of its radius
LEAST_TOUCH = 1e-12     # m3
CELLS = 160
TOOTH_STEPS = 12
MOST_POINTS = 1_500_000      # over the skin of one side; a coarser step above it
_SEEN: dict = {}


# ---- reading the shapes -----------------------------------------------------------------------------------------------------------------
def _rounds(shape) -> list[dict]:
    """The cylindrical faces of a shape: {'hole', 'r', 'at', 'way', 'low', 'high'}, low and high measured along `way` from `at`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    out, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        explorer.Next()
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cylinder = surface.Cylinder()
        axis, place = cylinder.Axis(), cylinder.Location()
        out.append({'hole': (face.Orientation() == TopAbs_REVERSED) == cylinder.Position().Direct(), 'r': cylinder.Radius(), 'round': surface.LastUParameter() - surface.FirstUParameter(),
                    'at': np.array([place.X(), place.Y(), place.Z()]), 'way': np.array([axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()]),
                    'low': surface.FirstVParameter(), 'high': surface.LastVParameter()})
    return out


def _off(a: dict, b: dict) -> float:
    """How far the axis of b lies from that of a; infinite when they are not parallel."""
    if abs(abs(float(a['way'] @ b['way'])) - 1) > 1e-4:
        return math.inf
    between = b['at'] - a['at']
    return float(np.linalg.norm(between - (between @ a['way']) * a['way']))


def _along(a: dict, b: dict) -> float:
    """The length along their axis that both cylinders have."""
    ends = [float((b['at'] + value * b['way'] - a['at']) @ a['way']) for value in (b['low'], b['high'])]
    return min(a['high'], max(ends)) - max(a['low'], min(ends))


def _bearing(first: list[dict], second: list[dict]) -> dict | None:
    """The widest shaft of one that stands in a hole of the other: {'play' (radius), 'length', 'at', 'way', 'r'}."""
    best = None
    for shafts, holes in ((first, second), (second, first)):
        for shaft in (row for row in shafts if not row['hole']):
            for hole in (row for row in holes if row['hole']):
                play = hole['r'] - shaft['r']
                if not -1e-5 <= play <= max(PLAY, 0.1 * hole['r']) or _off(hole, shaft) > max(OFF_AXIS, play + 1e-5):
                    continue
                length = _along(hole, shaft)
                if length > 1e-4 and (best is None or length * shaft['r'] > best['length'] * best['r']):
                    best = {'play': play, 'length': length, 'at': shaft['at'], 'way': shaft['way'], 'r': shaft['r']}
    return best


def _own_axis(shapes: list, rounds: list[dict]) -> dict | None:
    """The axis a part that stands in no bearing would turn on: of its cylinders nearest its middle, the one with the most surface."""
    from mtstudio.kernel.geometry_analysis import part_properties
    weighed = [part_properties(shape) for shape in shapes]
    whole = sum(volume for volume, _ in weighed)
    if whole <= 0 or not rounds:
        return None
    middle = np.array([sum(volume * centre[i] for volume, centre in weighed) / whole for i in range(3)])
    full = [row for row in rounds if row['round'] > math.pi * 0.9]
    size = lambda row: row['r'] * (row['high'] - row['low'])
    return max(full, key=lambda row: size(row) / (1e-3 + _off(row, {**row, 'at': middle})), default=None)


def _turned(shape, axis: dict, angle: float):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    move = gp_Trsf()
    move.SetRotation(gp_Ax1(gp_Pnt(*map(float, axis['at'])), gp_Dir(*map(float, axis['way']))), angle)
    return BRepBuilderAPI_Transform(shape, move, True).Shape()


# ---- gears ------------------------------------------------------------------------------------------------------------------------------
def _number(text) -> float | None:
    found = re.search(r'-?\d+(?:\.\d+)?', str(text or ''))
    return float(found.group()) if found else None


def _gear(meshes: list[dict]) -> dict | None:
    """What the gear maker wrote on the body. A wheel with a pinion on it has the words of one of the two only: its module then tells them apart."""
    for mesh in meshes:
        said = mesh.get('properties') or {}
        module, teeth = _number(said.get('Module')), _number(said.get('Teeth'))
        if module and teeth and 'Spur' in str(said.get('Description') or ''):
            return {'module': module, 'teeth': int(teeth), 'pressure': _number(said.get('Pressure angle')) or 20.0, 'shift': _number(said.get('Profile shift')) or 0.0}
    return None


def _jams(one: dict, other: dict, axis: dict, counts: set) -> bool:
    """Whether the two run into each other at every turn of the first through one tooth. A wheel with a pinion on it carries the words of one of the two gears, and the
    one that meshes may be the other: the distance alone would call a good pair of a watch's hour wheel a fault (2027-01-02). `counts`: the teeth it may have."""
    from mtstudio.kernel.geometry_contact import _shared_volume

    def shared(turn: float) -> float:
        return sum(_shared_volume(mine, its)[0] or 0.0 for mine in (_turned(shape, axis, turn) for shape in one['shapes']) for its in other['shapes'])

    for teeth in sorted(count for count in counts if count >= 5):
        step = 2 * math.pi / teeth / TOOTH_STEPS
        tried = {at * step: shared(at * step) for at in range(TOOTH_STEPS)}
        most, best = max(tried.values()), min(tried, key=tried.get)
        for _ in range(5):      # the free place of a close pair is narrower than a step
            if tried[best] < LEAST_TOUCH:
                break
            step /= 2
            tried |= {at: shared(at) for at in (best - step, best + step)}
            best = min(tried, key=tried.get)
        if tried[best] < max(LEAST_TOUCH, 0.005 * most):
            return False
    return True


def _mesh(a: str, b: str, parts: dict) -> str:
    from mtstudio.kernel.geometry_gears import working_distance
    one, two = _gear(parts[a]['meshes']), _gear(parts[b]['meshes'])
    first, second = parts[a]['axis'], parts[b]['axis']
    if not one or not two or not first or not second or abs(one['module'] - two['module']) > 1e-6:
        return ''
    stands = _off(first, second) * 1000
    if not math.isfinite(stands):
        return ''
    needs = working_distance(one['module'], (one['teeth'], two['teeth']), (one['shift'], two['shift']), math.radians(one['pressure']))
    if stands > needs + 1.5 * one['module']:      # so far apart that this is another pair of teeth on them, or no mesh at all: the gap check says that
        return ''
    if needs - 0.02 * one['module'] <= stands <= needs + 0.25 * one['module']:
        return ''
    if stands < needs and not _jams(parts[a], parts[b], first, {one['teeth'], round(2 * stands / one['module']) - two['teeth']}):
        return ''
    shifted = f', their profile shifts ({one["shift"]:g} and {two["shift"]:g}) counted' if one['shift'] or two['shift'] else ''
    return (f'{a} ({one["teeth"]} teeth) and {b} ({two["teeth"]} teeth) stand {stands:.4g} mm apart and module {one["module"]:g} needs {needs:.4g} mm{shifted}: '
            + ('the teeth run into each other and jam' if stands < needs else 'the teeth hardly reach each other') + f'. Move one to {needs:.4g} mm, and a little more for play')


# ---- a whole turn -----------------------------------------------------------------------------------------------------------------------
def _reach(meshes: list[dict], axis: dict) -> tuple[float, float, float]:
    """(how far from the axis, from which height, to which height) the bodies reach."""
    points = np.vstack([np.asarray(mesh['vertices'], float).reshape(-1, 3) for mesh in meshes]) - axis['at']
    up = points @ axis['way']
    return float(np.linalg.norm(points - up[:, None] * axis['way'], axis=1).max()), float(up.min()), float(up.max())


def _near(mesh: dict, axis: dict, reach: tuple) -> tuple[np.ndarray, np.ndarray]:
    """(the triangles of a body that come within `reach` of the axis, the longest side of each)."""
    corners = np.asarray(mesh['vertices'], float).reshape(-1, 3)[np.asarray(mesh['triangles'], int).reshape(-1, 3)]
    longest = np.sqrt(((corners - np.roll(corners, 1, axis=1)) ** 2).sum(axis=2)).max(axis=1)
    up = (corners - axis['at']) @ axis['way']
    out = np.linalg.norm(corners - axis['at'] - up[..., None] * axis['way'], axis=2).min(axis=1)
    near = (out - longest <= reach[0]) & (up.min(axis=1) <= reach[2]) & (up.max(axis=1) >= reach[1])
    return corners[near], longest[near]


def _round_points(corners: np.ndarray, longest: np.ndarray, axis: dict, side: np.ndarray, step: float) -> np.ndarray:
    """Points over those triangles as (distance from the axis, height along it, angle round it), no further apart than `step`."""
    rows, up = [], np.cross(axis['way'], side)
    for count in np.unique(counts := np.maximum(np.ceil(longest / step).astype(int), 1)):
        i, j = np.meshgrid(np.arange(count + 1), np.arange(count + 1), indexing='ij')
        keep = i + j <= count
        weights = np.column_stack([i[keep], j[keep], count - i[keep] - j[keep]]) / count
        rows.append(np.einsum('wc,tcx->twx', weights, corners[counts == count]).reshape(-1, 3))
    points = np.vstack(rows) - axis['at']
    x, y = points @ side, points @ up
    return np.column_stack([np.hypot(x, y), points @ axis['way'], np.arctan2(y, x)])


def _hits(moving: list, still: list, axis: dict) -> tuple[float, float, float] | None:
    """(angle in degrees, shared m3, height) at which the turning bodies share the most with the still ones, or None when a whole turn is free.

    The two can only meet where both reach the same distance from the axis at the same height, at whatever angle. Those places say which turn brings one
    onto the other, and the exact cut at those few turns decides: 360 cuts are not needed, and a thin shaft is not stepped over."""
    from mtstudio.kernel.geometry_contact import _shared_volume
    helper = np.array([1.0, 0, 0]) if abs(axis['way'][0]) < 0.9 else np.array([0, 1.0, 0])
    side = helper - (helper @ axis['way']) * axis['way']
    side /= np.linalg.norm(side)
    reach, theirs = _reach([mesh for mesh, _ in moving], axis), _reach([mesh for mesh, _ in still], axis)
    if reach[1] > theirs[2] or theirs[1] > reach[2]:
        return None
    extent = max(max(mesh['bounds'][k + 3] - mesh['bounds'][k] for k in range(3)) for mesh, _ in moving)
    step = max(extent / CELLS, 5e-5)
    a, b = ([found for mesh, _ in rows if len((found := _near(mesh, axis, reach))[0])] for rows in (moving, still))
    if not a or not b:
        return None
    while max(sum(float(((longest / step + 2) ** 2).sum()) / 2 for _, longest in rows) for rows in (a, b)) > MOST_POINTS:
        step *= 1.25
    a, b = (np.vstack([_round_points(*row, axis, side, step) for row in rows]) for rows in (a, b))
    cell = lambda rows: np.round(rows[:, 0] / step).astype(np.int64) * 1_000_003 + np.round(rows[:, 1] / step).astype(np.int64)
    (ours, first), (others, second) = (np.unique(cell(rows), return_index=True) for rows in (a, b))
    shared, mine, its = np.intersect1d(ours, others, assume_unique=True, return_indices=True)
    if not len(shared) or sum(_shared_volume(one, two)[0] or 0.0 for _, one in moving for _, two in still) > LEAST_TOUCH * 10:      # free, or they clash as drawn, which is told already
        return None
    turns = []
    for at in range(0, len(shared), max(1, len(shared) // 24)):
        turn = math.degrees(b[second[its[at]], 2] - a[first[mine[at]], 2]) % 360
        if all(min(abs(turn - other), 360 - abs(turn - other)) > 4 for other in turns):
            turns.append(turn)
    worst = None
    for turn in turns[:10]:
        placed = [_turned(shape, axis, math.radians(turn)) for _, shape in moving]
        cuts = [_shared_volume(one, two) for one in placed for _, two in still]
        volume = sum(found or 0.0 for found, _ in cuts)
        if volume > LEAST_TOUCH * 10 and (worst is None or volume > worst[1]):
            worst = (turn, volume, max((row for row in cuts if row[0]), key=lambda row: row[0])[1])
    return worst


def _held_with(joins: list[dict]) -> dict:
    """part -> every part that is fixed to it, over as many joins as it takes."""
    groups: dict = {}
    for join in joins:
        if LOOSE.search(join['how']) and not FIXED.search(join['how']):
            continue
        both = groups.get(join['part'], {join['part']}) | groups.get(join['to'], {join['to']})
        for name in both:
            groups[name] = both
    return groups


# ---- all of it --------------------------------------------------------------------------------------------------------------------------
def of(context, plan: dict, project: str, steps: dict, *, seconds: float = SECONDS) -> dict:
    """{'faults': [{'kind', 'where', 'detail'}], 'unseen': the joins there was no time for}. `steps`: step of the assembly -> the plan's part it places."""
    from mtstudio.harness.part_overlaps import _step
    end, parts = time.monotonic() + seconds, {}
    for mesh, shape in context.parts()[0]:
        name = steps.get(_step(mesh))
        if name:
            row = parts.setdefault(name, {'meshes': [], 'shapes': [], 'places': {}})
            row['meshes'].append(mesh), row['shapes'].append(shape)
            row['places'].setdefault(_step(mesh), []).append((mesh, shape))
    for row in parts.values():
        row['rounds'] = [item for shape in row['shapes'] for item in _rounds(shape)]
        row['axis'] = _own_axis(row['shapes'], row['rounds'])
    faults, unseen = [], []
    joins = [join for join in plan['joins'] if join['part'] in parts and join['to'] in parts]
    turning = {}
    for join in joins:
        a, b, how = join['part'], join['to'], join['how']
        if MESHES.search(how):
            for at, name in enumerate((a, b)):      # the plan worked the ratio out with these teeth
                meant = {row['teeth'][(row['part'], row['to']).index(name)] for row in joins if row.get('teeth') and name in (row['part'], row['to'])}
                made = _gear(parts[name]['meshes'])
                if join.get('teeth') and made and made['teeth'] not in meant and not any(row['kind'] == 'mesh' and row['where'] == [name] for row in faults):
                    faults.append({'kind': 'mesh', 'where': [name], 'detail': f'{name} has {made["teeth"]} teeth and the plan gives it {" and ".join(map(str, sorted(meant)))}: the ratio of the train is no longer what was asked'})
            if said := _mesh(a, b, parts):
                faults.append({'kind': 'mesh', 'where': [a, b], 'detail': said})
            for name, other in ((a, b), (b, a)):      # gears turn, whatever else the join says
                if len(parts[name]['places']) == 1:
                    turning.setdefault(name, (other, parts[name]['axis']))
            continue
        if not TURNS.search(how) or FIXED.search(how):
            continue
        bearing = _bearing(parts[a]['rounds'], parts[b]['rounds'])
        if bearing is None and parts[a]['rounds'] and not any(word in how.lower() for word in ('ball', 'flexure', 'living')):
            mine = any(not row['hole'] and row['round'] > 3 for row in parts[a]['rounds'])
            faults.append({'kind': 'bearing', 'where': [a, b], 'detail': f'The plan says {a} {how} {b}, and no round shaft of one stands in a round hole of the other: nothing holds {a} on its axis. '
                           + ('Lengthen its shaft into the hole, or put the hole where the shaft is' if mine else f'Give {b} a pin in the bore of {a}, or plan the axle as a part')})
        if len(parts[a]['places']) == 1 and ALL_ROUND.search(how):
            turning[a] = (b, bearing or parts[a]['axis'])
    held = _held_with(joins)
    near = {frozenset((join['part'], join['to'])) for join in joins}
    for name, (base, axis) in turning.items():
        group = held.get(name, {name})
        if axis is None or base in group or len(group) > 12:
            continue
        for mover in sorted(group):
            for other in sorted(set(parts) - group):
                if frozenset((mover, other)) in near or len(parts[mover]['places']) > 1:      # gears that mesh, a shaft in its hole: checked above
                    continue
                if time.monotonic() > end:
                    unseen.append(f'{mover} past {other}')
                    continue
                try:
                    found = _hits(list(zip(parts[mover]['meshes'], parts[mover]['shapes'])), list(zip(parts[other]['meshes'], parts[other]['shapes'])), axis)
                except Exception:   # noqa: BLE001  (a body without a mesh, or a cut Open CASCADE cannot make)
                    unseen.append(f'{mover} past {other}')
                    continue
                if found:
                    turn, volume, at = found
                    faults.append({'kind': 'swing', 'where': [mover, other], 'detail': f'{mover}{"" if mover == name else f", fixed to {name},"} hits {other} on its way round: at the worst they share '
                                   f'{volume * 1e9:.3g} mm3 round ({", ".join(f"{value * 1000:.4g}" for value in at)}) mm. Shorten one, or put them at different heights'})
    return {'faults': faults, 'unseen': unseen}


def _key(root, source_path: str, source: str, plan: dict) -> str:
    return hashlib.sha1(f'{root}{source_path}{source}{plan["joins"]}{[(name, (row or {}).get("hash")) for name, row in sorted((plan.get("built") or {}).items())]}'.encode()).hexdigest()


_ORDER: dict[str, dict] = {}


def order_for(root, source_path: str, source: str, context, *, seconds: float = 30.0) -> dict:
    """{part no straight way puts in place: [what stands in its way]} of a planned product (assembly_order.py); {} for any other model, or when there was no time."""
    from mtstudio.harness import assembly_order, part_overlaps, product_tools
    plan = product_tools.load(root, source_path)
    if not plan or not plan.get('approved') or not plan.get('joins'):
        return {}
    key = _key(root, source_path, source, plan)
    if key not in _ORDER:
        groups = {}
        for mesh, _ in context.parts()[0]:
            groups.setdefault(part_overlaps._step(mesh), []).append(mesh)
        found = assembly_order.plan(groups, seconds=seconds) if 1 < len(groups) <= assembly_order.MOST else {'stuck': {}}
        while len(_ORDER) >= 8:
            _ORDER.pop(next(iter(_ORDER)))
        _ORDER[key] = found['stuck']
    return _ORDER[key]


def for_draft(root, source_path: str, source: str, context, *, seconds: float = SECONDS) -> dict:
    """The same for an assembly with an agreed plan whose parts are all in; nothing for any other model."""
    from mtstudio.harness import product_tools
    from mtstudio.studio import project_places
    from mtstudio.studio.studio_commands import list_modules
    plan = product_tools.load(root, source_path)
    if not plan or not plan.get('approved') or not plan.get('joins'):
        return {'faults': [], 'unseen': []}
    parts = source_path.split('/')
    project = parts[1] if len(parts) > 2 else ''
    steps = {row['name']: name for row in list_modules(source) if (name := project_places.own_part(row.get('class'), project))}
    if len(set(steps.values())) < 2:
        return {'faults': [], 'unseen': []}
    key = _key(root, source_path, source, plan)
    if key not in _SEEN:      # the card is made when the agent says it is done and again when the proposal is filed
        found = of(context, plan, project, steps, seconds=seconds)
        while len(_SEEN) >= 8:
            _SEEN.pop(next(iter(_SEEN)))
        _SEEN[key] = found
    return _SEEN[key]
