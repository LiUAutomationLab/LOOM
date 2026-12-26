"""Send to Solid stress: one part of a Joint forces run at one moment, as a fitted study with nothing holding it (Simulation > Dynamics > Joint forces).

The part carries its joint forces and torques, its loads and springs, its weight and the forces of its own acceleration (motion/part_loads.py). They are in balance,
so the only holds are the three points that stop it drifting, and those must stay unloaded (physics/fitted_fea.py). A run that does not balance is refused.

Parts that move as one are studied as one glued piece: one mesh, each part with its own material and the mass it had in the run. Parts that overlap or do not
touch the rest stop it, by name. A part the person leaves out keeps its mass, as a force and a torque where it was nearest the rest.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from mtstudio.motion import part_loads, sim

ASSUMED = ('The part is taken as rigid while it moves: its own bending does not change the forces.', 'Each force is spread over the whole face shown, not only where a pin presses.')


GLUED = 'The parts are glued where they touch. Bolts, welds and contact inside the group are not checked, so the real joints may be weaker and more flexible.'
CONTACT = 'Pairs set to Contact press, come apart and slide; the rest are glued. Bolts are not tightened: nothing presses the parts together before the forces act, so a bolted joint can open here that would stay closed.'
BOLTED = 'Pairs set to Contact press, come apart and slide; the rest are glued. Each bolt marked is tightened first; then its length is locked and the forces of the moment come on.'
THREADS = 'Threads are glued where the bolt touches its thread, and thread stress is not checked. Loosening, fatigue and thread stripping are not checked either. Peaks under the head and at the threads are not reliable.'
SMALL = 0.01                  # a part under this share of the volume of its group is suggested to be left out
LONG = 10.0                   # minutes: a run expected to take longer is asked about first


def _rounds(kept):
    """The holes and pins of a shape, found once for each run."""
    known = kept.setdefault('rounds', {})

    def of(shape):
        if id(shape) not in known:
            known[id(shape)] = part_loads.cylinders(shape)
        return known[id(shape)]
    return of


def _shapes_of(kept, wanted) -> dict:
    from mtstudio.kernel.geometry_export import _shapes
    known = kept.setdefault('shapes', {})
    new = [key for key in wanted if key not in known]
    if new:
        found, _ = _shapes([kept['meshes'][key] for key in new])
        known.update({**dict.fromkeys(new), **{str(mesh['id']): shape for mesh, shape in found}})
    return {key: known[key] for key in wanted if known[key] is not None}


def _setup(root: Path, payload: dict):
    """(the run, what works on the part or group, the exact shape of every member that is not left out)."""
    kept = part_loads.last(root, str(payload.get('path') or ''))
    rows = part_loads.moment(kept, str(payload.get('part') or ''), payload.get('time'))
    out = [key for key in rows['parts'] if key in set(payload.get('leave') or [])]
    if len(out) == len(rows['parts']):
        raise ValueError('Keep at least one part.')
    rows['out'], rows['meshed'] = out, [key for key in rows['parts'] if key not in out]
    mine = _shapes_of(kept, rows['meshed'])
    missing = [part_loads.label(kept, key) for key in rows['meshed'] if key not in mine]
    if missing:
        raise ValueError(f"{', '.join(missing[:4])} has no exact solid, and this study needs one.")
    picked, rounds = payload.get('faces') or {}, _rounds(kept)
    largest = max((float(np.linalg.norm(force['force'])) for force in rows['forces']), default=0.0)
    for force in rows['forces']:
        # nothing to put on: no face to ask for
        force['none'] = float(np.linalg.norm(force['force'])) <= 1e-9 * max(largest, 1e-9) and float(np.linalg.norm(force['moment'])) <= 1e-12
        if force['none']:
            force.update(face=None, ask='')
        elif picked.get(force['name']):
            force.update(face=part_loads.at_point(mine, picked[force['name']], rounds), ask='')
        else:
            found = part_loads.suggest(force, mine, list(_shapes_of(kept, force.get('other') or []).values()), rounds)
            force.update(face=found['face'], ask=found['why'])
    return kept, rows, mine


def parts(root, payload: dict) -> dict:
    """What of the last run can be sent: parts that move alone, and groups that move as one."""
    kept = part_loads.last(root, str(payload.get('path') or ''))
    return {'run_id': kept['id'], 'parts': part_loads.parts(kept)}


def check(root, payload: dict) -> dict:
    """The forces at this moment, each with its suggested face and the triangles to show it. Runs no solve."""
    kept, rows, _ = _setup(Path(root), payload)
    out = []
    for force in rows['forces']:
        face = force['face']
        out.append({key: force[key] for key in ('name', 'kind', 'at', 'force', 'moment', 'none', 'ask')} | {
            'face': None if face is None else {'words': face['words'], 'why': face['why'], 'at': face['at'], 'part': face['part'], 'picture': part_loads.picture(face['faces'])}})
    problem, members = _problem(kept, rows), []
    if len(rows['parts']) > 1:
        volumes = {key: abs(float(kept['meshes'][key].get('volume') or 0.0)) for key in rows['parts']}
        for key in rows['parts']:
            members.append({'part': key, 'label': part_loads.label(kept, key), 'material': kept['meshes'][key].get('material') or '', 'mass_kg': sim.body_mass(kept['meshes'], [key])[0],
                            'small': len(rows['parts']) > 3 and volumes[key] < SMALL * sum(volumes.values()), 'out': key in rows['out']})
    return {'part': rows['part'], 'label': rows['label'], 'time': rows['time'], 'run_id': rows['run_id'], 'mass_kg': rows['mass_kg'], 'material': kept['meshes'][rows['part']].get('material') or '', 'forces': out,
            'motion': rows['motion'], 'members': members, 'assumed': [*ASSUMED, *([GLUED] if members else [])], 'problem': problem,
            'ready': not problem and all(force['none'] or force['face'] for force in rows['forces'])}


def _problem(kept, rows) -> str:
    bare = [key for key in rows['parts'] if not kept['meshes'][key].get('material') and (key in rows['meshed'] or sim.part_mass(kept['meshes'][key]) is None)]
    if not bare:
        return ''
    if len(rows['parts']) == 1:
        return 'This part has no material, so the run weighed it as water. Give it a material in the model and run Joint forces again.'
    return f"No material: {', '.join(part_loads.label(kept, key) for key in bare[:6])}{f' and {len(bare) - 6} more' if len(bare) > 6 else ''}. Give every part a material in the model and run Joint forces again."


def _model(root, payload, kept, rows):
    """The exact solids, each with the mass it had in the run, nothing on them yet."""
    from dataclasses import replace
    from mtstudio.physics.fitted_fea import HEAL, MM, _volume
    from mtstudio.studio import studio_simulation as studio
    model = studio._exact_model(root, payload, [kept['meshes'][key] for key in rows['meshed']])
    model.free, model.group = True, len(rows['parts']) > 1
    for index, key in enumerate(rows['meshed']):
        model.rows[index]['name'] = part_loads.label(kept, key)
    for row in model.healed:
        model.notes.append(f"{part_loads.label(kept, rows['meshed'][row['row']])}: a corner is drawn loosely in the model, its edges end up to {row['loose_mm']:.1f} mm apart. "
                           f"It was made again from the part's own faces: nothing moved more than {HEAL} mm and the volume changed by {100 * abs(row['volume']):.4f} %.")
    for index, key in enumerate(rows['meshed']):
        volume = sum(_volume(solid) for solid, row in model.whole if row == index) / MM ** 3      # as drawn: where two overlap, both count, as in the run
        row, mass, name = model.rows[index], sim.body_mass(kept['meshes'], [key])[0], part_loads.label(kept, key)
        density, plain = mass / max(volume, 1e-18), row['material'].density
        stated = abs(density / plain - 1) > 0.002
        if stated and not any(index in pair[:2] for pair in model.overlaps):      # the part states its mass: spread evenly over the shape, as the run took it
            model.notes.append(f'{name} states its own mass, {mass:.4g} kg: it is spread evenly over the shape, as in the run. Its material alone would weigh {plain * volume:.4g} kg.')
        row['material'] = replace(row['material'], density=density) if stated else replace(row['material'])      # its own copy: one answer for each part
    return model


def _pressing(payload, rows) -> dict:
    """{(index, index): friction} of the pairs set to Contact. A friction value is typed by the person, never taken for granted."""
    out = {}
    for pair in payload.get('contact') or []:
        if pair.get('a') in rows['out'] or pair.get('b') in rows['out']:
            continue
        if pair.get('a') not in rows['meshed'] or pair.get('b') not in rows['meshed'] or pair['a'] == pair['b']:
            raise ValueError('Contact is set between parts that are not in this group.')
        value = pair.get('friction')
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 5:
            raise ValueError('Type a friction value from 0 to 5 for every pair set to Contact. 0 slides freely.')
        out[tuple(sorted(rows['meshed'].index(pair[side]) for side in 'ab'))] = float(value)
    return out


def _tightening(payload, rows) -> dict:
    """{index: (force in N, how it was given)} of the parts marked as bolts. The force is typed, or it follows from a typed torque, diameter and K: F = T / (K d). Nothing is filled in."""
    def typed(row, key, least, most, what):
        value = row.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not least < value <= most:
            raise ValueError(f'Type {what} for every bolt.')
        return float(value)
    out = {}
    for row in payload.get('bolts') or []:
        if row.get('part') in rows['out']:
            continue
        if row.get('part') not in rows['meshed']:
            raise ValueError('A bolt is marked that is not in this group.')
        if row.get('torque') is None and row.get('diameter') is None and row.get('k') is None:
            found = typed(row, 'force', 0, 1e8, 'a tightening force above 0'), 'typed'
        else:
            torque, wide, k = typed(row, 'torque', 0, 1e7, 'a torque above 0'), typed(row, 'diameter', 0, 1000, 'a diameter above 0'), typed(row, 'k', 0, 5, 'a K above 0')
            found = torque / (k * wide / 1000), f'{torque:.4g} N m / ({k:.4g} x {wide:.4g} mm)'
        out[rows['meshed'].index(row['part'])] = found
    return out


def _threads(payload, rows, tight) -> set:
    """{(index of the screw, index of the part with its hole)} the overlaps the person confirmed to be threads. Only a part marked as a bolt has one."""
    out = set()
    for row in payload.get('threads') or []:
        if row.get('screw') in rows['out'] or row.get('hole') in rows['out']:
            continue
        if row.get('screw') not in rows['meshed'] or row.get('hole') not in rows['meshed']:
            raise ValueError('A thread is confirmed between parts that are not in this group.')
        pair = rows['meshed'].index(row['screw']), rows['meshed'].index(row['hole'])
        if pair[0] not in tight:
            raise ValueError('A thread is confirmed for a part that is not marked as a bolt. Mark it, and type what tightens it.')
        out.add(pair)
    return out


def _seated(model, confirmed=None) -> tuple[list, dict]:
    """Widen the holes of the threads that overlap: the confirmed ones, or every one when none are given (to see how the parts would meet).
    (what each screw shares with its hole, {(row, row): why the overlap is not a thread})."""
    found, why = [], {}
    for a, b in sorted({(a, b) for a, b, _ in model.overlaps}):
        for screw, part in ((a, b), (b, a)):
            try:
                found.append(model.thread(screw, part))
                break
            except ValueError as reason:
                why[(screw, part)] = str(reason)
    wanted = [(row['screw_row'], row['hole_row']) for row in found]
    if confirmed is not None:
        for screw, part in confirmed - set(wanted):
            raise ValueError(f"{model.rows[screw]['name']} and {model.rows[part]['name']}: the screw {why.get((screw, part), 'does not overlap it')}. This is not a thread in its hole, so it is not cut to fit.")
        wanted = [pair for pair in wanted if pair in confirmed]
    if wanted:
        model.seat(wanted)
    return found, why


def _lighter(model) -> list:
    """What cutting the holes to their threads takes away: told, and never more than 1 % of the mass."""
    from mtstudio.physics.fitted_fea import MM
    notes, gone = [], 0.0
    for row in model.threads:
        less = row['mm3'] / MM ** 3 * model.rows[row['hole_row']]['material'].density
        gone += less
        notes.append(f"{model.rows[row['screw_row']]['name']} is drawn {row['mm3']:.3g} mm³ into {model.rows[row['hole_row']]['name']}: its {row['screw']:.3g} mm thread in a {row['hole']:.3g} mm hole, over {row['length']:.3g} mm. "
                     f"For this calculation only, the hole is cut to the screw and glued along the thread, so that mass, {1000 * less:.3g} g, counts once. Your model is not changed.")
    from mtstudio.physics.fitted_fea import _volume
    whole = gone + sum(_volume(solid) / MM ** 3 * model.rows[row]['material'].density for solid, row in model.whole)
    if gone > 0.01 * whole:
        raise ValueError(f'The threads that overlap their holes are {100 * gone / whole:.2g} % of the mass, more than 1 %, so the forces of the run no longer fit. Draw the holes to size.')
    return notes


def _bolts_met(model, rows, marked=()) -> tuple[list, list]:
    """(the parts that look like bolts or are marked as one, each with the pairs it clamps; the pairs that no bolt in the model holds together)."""
    from mtstudio.physics import bolts
    pairs = [tuple(pair['rows']) for pair in model.touching()]
    named = [index for index in range(len(model.rows)) if index in marked or bolts.looks_like_one(model.solids, index)]
    held, out, key = set(), [], lambda pair: {'a': rows['meshed'][pair[0]], 'b': rows['meshed'][pair[1]]}
    for index in named:
        clamps = bolts.clamped(model.solids, index)
        held |= set(clamps)
        out.append({'part': rows['meshed'][index], 'label': model.rows[index]['name'], 'clamps': [key(pair) for pair in clamps]})
    return out, [key(pair) for pair in pairs if pair not in held and not set(pair) & set(named)]


def _press(model, pressing) -> None:
    for (a, b), friction in pressing.items():
        model.press(a, b, friction)


def _met(kept, rows, model) -> tuple[list, list]:
    """(overlaps [{a, b, labels, mm3}], parts that do not touch the rest [{part, label, gap_mm}])."""
    name = lambda index: part_loads.label(kept, rows['meshed'][index])
    sizes = {}
    for a, b, volume in model.overlaps:
        sizes[(a, b)] = sizes.get((a, b), 0.0) + volume
    over = [{'a': rows['meshed'][a], 'b': rows['meshed'][b], 'labels': [name(a), name(b)], 'mm3': volume} for (a, b), volume in sorted(sizes.items(), key=lambda item: -item[1])]
    return over, [{'part': rows['meshed'][index], 'label': name(index), 'gap_mm': 1000 * gap} for index, gap in model.apart()]


def _unconfirmed(threads) -> str:
    if not threads:
        return ''
    return (f"Screws drawn larger than their holes, as threads are: {'; '.join(' in '.join(row['labels']) + ' by {:.3g} mm³'.format(row['mm3']) for row in threads[:4])}{f' and {len(threads) - 4} more' if len(threads) > 4 else ''}. "
            'Mark each screw as a bolt and confirm its thread, or leave it out.')


def _stopped(over, apart) -> str:
    more = lambda rows: f' and {len(rows) - 4} more' if len(rows) > 4 else ''
    if over:
        return (f"Parts overlap: {'; '.join(' and '.join(row['labels']) + ' by {:.3g} mm³'.format(row['mm3']) + (f" (the screw {row['why']})" if row.get('why') else '') for row in over[:4])}{more(over)}. In the model, move or resize one of the two until they only touch, or cut one out of the other. Or leave one of the two out."
                     + (' ' + _stopped([], apart) if apart else ''))
    if apart:
        return (f"Parts that do not touch the rest: {'; '.join(row['label'] + (' ({:.3g} mm away)'.format(row['gap_mm']) if row['gap_mm'] > 1e-6 else ' (only an edge or a point)') for row in apart[:4])}{more(apart)}. "
                'In the model, move or resize each until its faces touch the rest, or add the part that holds it. Or leave it out: its mass is kept.')
    return ''


def glue(root, payload: dict) -> dict:
    """How the parts of a group meet, and how large the run will be. Makes the first mesh, solves nothing."""
    from mtstudio.physics import fitted_fea
    from mtstudio.studio import studio_simulation as studio
    kept, rows, _ = _setup(Path(root), payload)
    if _problem(kept, rows):
        raise ValueError(_problem(kept, rows))
    pressing, tight = _pressing(payload, rows), _tightening(payload, rows)
    confirmed = _threads(payload, rows, tight)
    known, key = kept.setdefault('glued', {}), (tuple(rows['meshed']), str(payload.get('size') or ''), tuple(sorted(pressing.items())), tuple(sorted(tight)), tuple(sorted(confirmed)))
    if key not in known:
        with studio._FITTED:
            model = _model(Path(root), payload, kept, rows)
            over = _met(kept, rows, model)[0]
            threads, why = _seated(model)      # all of them, to see how the parts meet once they are confirmed
            both = lambda row: (rows['meshed'].index(row['a']), rows['meshed'].index(row['b']))
            missing = confirmed - {(row['screw_row'], row['hole_row']) for row in threads}
            for screw, part in missing:
                raise ValueError(f"{model.rows[screw]['name']} and {model.rows[part]['name']}: the screw {why.get((screw, part), 'does not overlap it')}. This is not a thread in its hole, so it is not cut to fit.")
            threads = [{'screw': rows['meshed'][row['screw_row']], 'hole': rows['meshed'][row['hole_row']], 'labels': [model.rows[row['screw_row']]['name'], model.rows[row['hole_row']]['name']], 'mm3': row['mm3'],
                        'screw_mm': row['screw'], 'hole_mm': row['hole'], 'length_mm': row['length'], 'confirmed': (row['screw_row'], row['hole_row']) in confirmed} for row in threads]
            ringed = {frozenset((row['screw'], row['hole'])) for row in threads}
            over = [row for row in over if frozenset((row['a'], row['b'])) not in ringed]
            for row in over:
                a, b = both(row)
                row['why'] = why.get((a, b) if a in tight else (b, a), '') if {a, b} & set(tight) else ''
            _press(model, pressing)
            apart = _met(kept, rows, model)[1]
            pairs = [{'a': rows['meshed'][a], 'b': rows['meshed'][b], 'labels': [model.rows[a]['name'], model.rows[b]['name']], 'area_mm2': 1e6 * pair['area'], 'point': pair['point'] is not None}
                     for pair in model.touching() for a, b in [pair['rows']]]
            looks, bare = _bolts_met(model, rows, tight)
            open_ = [row for row in threads if not row['confirmed']]
            out = {'pairs': pairs, 'threads': threads, 'bolts': looks, 'unbolted': bare, 'overlaps': over, 'apart': apart, 'stopped': ' '.join(filter(None, (_stopped(over, apart), _unconfirmed(open_)))), 'elements': None, 'minutes': None}
            if not out['stopped']:
                for index, (force, _) in tight.items():
                    model.tighten(index, force)
                if tight and not pressing:
                    raise ValueError('Every pair is glued, so tightening a bolt says nothing about the joint. Set the pairs that the bolt presses together to Contact.')
                try:
                    out.update(fitted_fea.expected(model.first_mesh(), model.around, max(pressing.values()) if pressing else None))
                except ValueError as problem:
                    out['why'] = str(problem).split(' Use the Quick solver')[0]
                    out['stopped'] = f"This group could not be meshed on this computer. {out['why']} Leaving out small parts can help."
        known[key] = out
    found = dict(known[key])
    if not found['stopped']:
        import psutil
        free = psutil.virtual_memory().available / 1e9
        if found['gb'] > free:
            found['free_gb'] = round(free, 1)
            found['stopped'] = f"This run needs about {found['gb']:.1f} GB of memory and {free:.1f} GB is free on this computer. Close other programs, or leave out small parts."
    return {**found, 'long': bool(found['minutes'] and found['minutes'] > LONG)}


def _left_out(kept, rows, model) -> list:
    """Every part left out puts on the rest what its mass asks, where it was nearest."""
    motion, notes = {key: np.array(value) for key, value in rows['motion'].items()}, []
    spin, up = motion['spin'], motion['spin_up']
    for key, shape in ((key, _shapes_of(kept, [key]).get(key)) for key in rows['out']):
        name = part_loads.label(kept, key)
        if shape is None:
            raise ValueError(f'{name} has no exact solid, so where it sits is not known. Keep it, or give it one.')
        mass, at, inertia, _ = sim.body_mass(kept['meshes'], [key])
        force = mass * (motion['gravity'] - motion['acceleration'] - np.cross(up, at) - np.cross(spin, np.cross(spin, at)))
        place = model.carry(shape, force, -(inertia @ up + np.cross(spin, inertia @ spin)), at)
        notes.append(f"{name} is left out. Its mass, {mass:.3g} kg, is carried within {1000 * place['reach']:.3g} mm of the nearest place on the rest" + (f", {1000 * place['gap']:.2g} mm away." if place['gap'] > 1e-6 else '.'))
    return notes


def run(root, payload: dict) -> dict:
    from mtstudio.studio import studio_simulation as studio
    root = Path(root)
    kept, rows, _ = _setup(root, payload)
    if _problem(kept, rows):
        raise ValueError(_problem(kept, rows))
    open_ = [force['name'] for force in rows['forces'] if not force['none'] and not force['face']]
    if open_:
        raise ValueError(f"Pick the face that carries the force of {', '.join(open_)}.")
    group = len(rows['parts']) > 1
    if group:
        size = glue(root, payload)
        if size['stopped']:
            raise ValueError(size['stopped'])
        if size['long'] and not payload.get('long'):
            raise ValueError(f"This run is expected to take about {size['minutes']:.0f} minutes. Confirm it first, or leave out small parts.")
    model = _model(root, payload, kept, rows)
    if not group and len(model.solids) != 1:
        raise ValueError(f"{rows['label']} is {len(model.solids)} separate solids: this study takes one.")
    pressing, tight = (_pressing(payload, rows), _tightening(payload, rows)) if group else ({}, {})
    confirmed = _threads(payload, rows, tight) if group else set()
    if confirmed:
        _seated(model, confirmed)
        model.notes.extend(_lighter(model))
    _press(model, pressing)
    for index, (force, _) in tight.items():
        model.tighten(index, force)
    motion = rows['motion']
    model.accelerate(motion['gravity'], motion['acceleration'], motion['spin'], motion['spin_up'])
    model.notes.extend(_left_out(kept, rows, model))
    for force in rows['forces']:
        if not force['none']:
            model.wrench({**force['face'], 'row': rows['meshed'].index(force['face']['part']) if group else None}, force['force'], force['moment'], force['at'])
    with studio._FITTED:
        result = model.solve(0.0, modes=0)
    moment = f"{rows['time']:.4g} s"
    source = {'run_id': rows['run_id'], 'stamp': rows['stamp'], 'model': str(payload.get('path')), 'part': rows['part'], 'label': rows['label'], 'time_s': rows['time'], 'motion': motion,
              'joint_faces': {force['name']: force['face']['words'] for force in rows['forces'] if force['face']}, **({'parts': rows['parts'], 'left_out': rows['out']} if group else {})}
    free = result.free
    result.notes[:0] = [f"{rows['label']} at {moment} of the Joint forces run {rows['run_id']}, held by nothing: joint forces, weight and acceleration are in balance.", *ASSUMED, *(([BOLTED, THREADS] if tight else [CONTACT] if pressing else [GLUED]) if group else [])]
    hand = [{'check': 'Joint forces, weight and acceleration forces add up to nothing, within 1 % of the largest', 'hand': '0 N', 'solver': f"{free['force_error_n']:.2g} N of {free['largest_force_n']:.4g} N", 'ok': True},
            {'check': 'Their torques add up to nothing, within 1 %', 'hand': '0 N m', 'solver': f"{free['moment_error_nm']:.2g} N m", 'ok': True},
            {'check': 'The three points that only stop it drifting carry next to nothing, under 1 % of the largest force', 'hand': '0 N', 'solver': f"{free['hold_n']:.2g} N", 'ok': True}]
    more = {'free': free, 'from_run': source}
    if pressing:
        hand.append({'check': 'The forces on every piece between the contacts add up to nothing, within 1 % of the largest', 'hand': '0 N', 'solver': f'{model.pieces_off:.2g} N', 'ok': True})
    if group:
        meshed = _mesh_mass(model, result)
        total = meshed + sum(sim.body_mass(kept['meshes'], [key])[0] for key in rows['out'])
        hand.append({'check': 'The mass of the mesh and of the parts left out is the mass in the run, within 1 %', 'hand': f"{rows['mass_kg']:.4g} kg", 'solver': f'{total:.4g} kg', 'ok': bool(abs(total / rows['mass_kg'] - 1) < 0.01)})
        more.update(_answers(kept, rows, model, result))
        for bolt in result.bolts:
            how = tight[bolt['row']][1]
            hand.append({'check': f"{model.rows[bolt['row']]['name']}: the force in the shank after tightening, within 1 %" + ('' if how == 'typed' else f', from {how}'), 'hand': f"{bolt['typed']:.4g} N", 'solver': f"{bolt['tightened']:.4g} N", 'ok': True})
    case = {'supports': [], 'loads': [{'at': force['at'], 'force': force['force'], 'moment': force['moment'], 'name': force['name']} for force in rows['forces'] if not force['none']], 'gravity': False}
    return studio._fitted_answer(root, payload, f"{rows['label']} at {moment}", case, model, result, hand, more)


def _mesh_mass(model, result) -> float:
    from mtstudio.physics.fitted_fea import MM, _weights
    density = np.array([model.rows[row]['material'].density for _, row in model.solids])[result.mesh.solid]
    return float((density[:, None] * _weights(result.mesh.nodes, result.mesh.tets)).sum() / MM ** 3)


def _answers(kept, rows, model, result) -> dict:
    """The answer for each part, the one nearest its limit first."""
    out = []
    for key, row, found in zip(rows['meshed'], model.rows, result.by_part):
        factor = found['safety_factor']
        out.append({'part': key, 'label': part_loads.label(kept, key), 'material': row['material'].name, 'max_von_mises_mpa': found['peak'], 'at': found['at'], 'safety_factor': None if factor is None else float(factor),
                    'near_glue': found['near_glue'], 'near_corner': found['near_corner'], 'near_edge': found['near_edge'], 'clear_mpa': found['clear_peak'], 'change': float(found['change']),
                    'clear_change': None if found['clear_change'] is None else float(found['clear_change'])})
    out.sort(key=lambda row: (row['safety_factor'] is None, row['safety_factor'] or 0, -row['max_von_mises_mpa']))
    return {**({'pairs': _pairs(rows, model, result)} if result.pairs else {}), **({'bolts': _bolts(rows, model, result)} if result.bolts else {}), 'parts': out, 'around': result.around, 'nearest': out[0]['label'] if out[0]['safety_factor'] is not None else None}


def _pairs(rows, model, result) -> list:
    """What each pair in contact does: how much of it presses, how hard, and whether it slides. Forces in N, pressure in MPa, lengths in mm."""
    from mtstudio.physics.fitted_fea import _face_shares
    out = []
    for pair in result.pairs:
        a, b = pair['rows']
        whole = None if pair['point'] else float(_face_shares(result.mesh.nodes, result.mesh.faces[pair['a']]).sum())
        limit = pair['friction'] * pair['normal']
        out.append({'a': rows['meshed'][a], 'b': rows['meshed'][b], 'labels': [model.rows[a]['name'], model.rows[b]['name']], 'friction': pair['friction'], 'point': pair['point'],
                    'state': 'open' if pair['area'] <= 0 else 'slides' if pair['shear'] >= 0.98 * limit and pair['friction'] and limit > 0 else 'presses',
                    'area_mm2': float(pair['area']), 'whole_mm2': whole, 'normal_n': float(pair['normal']), 'friction_n': float(pair['shear']), 'pressure_mpa': float(pair['pressure'].max()),
                    'gap_mm': pair['gap'], 'slip_mm': pair['slip'], **({'tightened_n': float(pair['tightened'])} if 'tightened' in pair else {})})
    return out


def _bolts(rows, model, result) -> list:
    """What each tightened bolt carries across the middle of its free shank. Forces in N, stress in MPa, lengths in mm. The safety factor is of F / A against yield, on the shank as drawn."""
    return [{'part': rows['meshed'][bolt['row']], 'label': model.rows[bolt['row']]['name'], 'typed_n': bolt['typed'], 'tightened_n': bolt['tightened'], 'force_n': bolt['force'], 'shear_n': bolt['shear'],
             'bending_nmm': bolt['bending'], 'stress_mpa': bolt['stress'], 'bending_mpa': bolt['bending_stress'], 'safety_factor': bolt['safety_factor'], 'diameter_mm': bolt['diameter'], 'free_mm': bolt['free']} for bolt in result.bolts]
