"""Find mates (gap audit AS-160): the mates that would hold the parts of an assembly where they stand, such as one that came in from a STEP file.

  component.find_mates       {}                      a read: what could be written, with nothing changed
  component.add_found_mates  {mates?: [id ...]}      the ones ticked (all without the list), written into the file

The parts are compared where their boxes touch (kernel/mate_contacts: shared axes, flat faces on each other). One part stays where it is; from there
each next part, the best held one first, is given the fewest contacts that take away what motion it has left towards the parts before it. A contact
that takes nothing more away is left out. A fastener gets one insert mate: its axis on the hole's and its seat on the face.

No part may move. The mates are written, the file is built, and every body is compared with where it stood: a mate that moves one more than
SHIFT is taken out again. The same check is made when the ticked ones are written.

A mate is written as a line (language/mt_mate_lines: `mate pin.body.round in plate.body.wall;`) when the part is not held by a mate in the long form,
else as a Constrain step with its picks on the parts."""
from __future__ import annotations

import hashlib
import re
import time
from collections import OrderedDict
from pathlib import Path

SHIFT = 1e-5        # metres: how far a body may be from where it stood
ROUNDS = 8          # builds in which mates that move something are taken out
LIMIT = 600         # parts on one level
FASTENER = re.compile(r'^(?:bolt|screw|nut|washer|rivet|fastener|stud|setscrew|capscrew|locknut|din|iso)s?$', re.I)
SAYS = {'insert': 'fastener in hole', 'in': 'round part in hole', 'on': 'face on face', 'holes': 'holes in line', 'stacked': 'round parts in line'}
ORDER = {'insert': 0, 'in': 1, 'on': 2, 'holes': 3, 'stacked': 4}
_found: OrderedDict = OrderedDict()


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


def is_fastener_class(text: str) -> bool:
    """Whether a part is a fastener: a standard one, or one called so: HexBolt_M6x20, Bolts_2, ISO_4017."""
    from mtstudio.studio.assembly_mates import FASTENERS
    words = re.sub(r'([a-z])([A-Z])', r'\1 \2', str(text).rsplit('.', 1)[-1])
    return bool(FASTENERS.match(str(text))) or any(FASTENER.match(word) for word in re.split(r'[^A-Za-z]+', words))


# ---------------------------------------------------------------- the parts as they stand
def _built(root, path, source):
    """({id: body}, what went wrong, the warnings) of the file's text."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    wire = (result.get('geometry') or {}).get('wireframe') or result.get('wireframe') or {}
    return {mesh['id']: mesh for mesh in wire.get('meshes') or [] if isinstance(mesh, dict)}, \
        result.get('evaluation_error') or result.get('compilation_error') or '', list(result.get('warnings') or [])


class Part:
    """One component of the file: a part, or a whole sub-assembly, with its bodies where they stand."""

    def __init__(self, row, reference, kind):
        self.name, self.cls, self.reference, self.many = row['name'], row['class'], reference, kind != 'Solid'
        self.fastener, self.path = is_fastener_class(self.cls), ''
        self.bodies, self.held, self.start, self.long = [], None, None, False

    def close(self):
        import numpy as np
        self.low, self.high = np.min([body['low'] for body in self.bodies], 0), np.max([body['high'] for body in self.bodies], 0)
        from mtstudio.kernel.mate_contacts import Held
        self.held = Held((self.low + self.high) / 2, float(np.linalg.norm(self.high - self.low)) / 2)
        self.start = self.held.basis
        self.size = float(np.prod(np.maximum(self.high - self.low, 1e-4)))

    def again(self):
        """What holds it before any found mate."""
        from mtstudio.kernel.mate_contacts import Held
        held = Held(self.held.middle, self.held.size)
        held.basis = self.start
        return held


def _parts(root, source, meshes) -> tuple[dict, dict, int]:
    """({name: Part}, the assembly's record, how many bodies are no part of their own: welds, copies)."""
    import numpy as np
    from mtstudio.harness.assembly_evaluators import mate_record
    from mtstudio.kernel import mate_contacts, named_faces
    from mtstudio.kernel.geometry_kernel import spec_of
    from mtstudio.studio.assembly_mates import MATE, PLACEMENT
    record, parts, other = mate_record(root, source), {}, 0
    listed = {row['name']: row for row in record['components'] if row['count'] == 1}
    steps = _sc()._rows(source)
    for mesh in meshes.values():      # the last call is the file itself: without it the outermost one is a step of the file
        chain = [link for link in mesh.get('mt_call_chain') or [] if '.' in str(link.get('instance_path') or '')]
        mesh = {**mesh, 'mt_call_chain': chain}
        names = [link['instance_path'].split('.')[1] for link in chain]
        name = next((name for name in names if name in listed), '')
        last = (steps.get(names[-1]) or {}).get('class') or '' if names else ''
        row = listed.get(name) if names and (names[-1] == name or MATE.match(last) or PLACEMENT.match(last)) else None      # else a copy a pattern made of it
        try:
            mesh = {**mesh, 'build': spec_of(mesh)}
        except ValueError:      # a surface
            row = None
        if row is not None and name not in parts:
            try:
                parts[name] = Part(row, *_sc().standing_body(root, source, name))
            except (ValueError, KeyError):
                listed.pop(name)
                row = None
        if row is None:
            other += 1
            continue
        parts[name].path = next((link.get('source_path') for link in chain if link['instance_path'].count('.') == 1 and link['instance_path'].endswith('.' + name)), '') or ''
        spec, move = named_faces.own_shape(mesh)
        turn = np.array([[move.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
        shift = np.array([move.Value(i, 4) for i in (1, 2, 3)])
        parts[name].bodies.append({'mesh': mesh, 'faces': mate_contacts.faces_of(spec), 'spec': spec, 'pose': (turn, shift), 'move': move,
                                   'low': np.array(mesh['bounds'][:3]), 'high': np.array(mesh['bounds'][3:])})
    for part in parts.values():
        part.close()
    return parts, record, other


def _contacts(parts) -> tuple[dict, int]:
    """{(name, name): [contact]} of the parts whose boxes touch, the contact's `a` on the first; and how many pairs of bodies were compared."""
    import numpy as np
    from mtstudio.kernel.mate_contacts import between
    rows = [(part, index, body) for part in parts.values() for index, body in enumerate(part.bodies)]
    low, high, room = np.array([body['low'] for _, _, body in rows]), np.array([body['high'] for _, _, body in rows]), 2e-5
    out, compared = {}, 0
    for at, (part, index, body) in enumerate(rows):
        near = np.nonzero(np.all((low[at + 1:] <= high[at] + room) & (high[at + 1:] >= low[at] - room), axis=1))[0]
        for other in near + at + 1:
            mate, number, second = rows[other]
            if mate is part:
                continue
            compared += 1
            for row in between(body, second, part.fastener or mate.fastener):
                out.setdefault((part.name, mate.name), []).append({**row, 'ia': index, 'ib': number})
    return out, compared


def _seen_from(contacts, part, other):
    """The contacts of two parts with the part's own side first."""
    if (part, other) in contacts:
        return contacts[part, other]
    return [{**row, 'a': row['b'], 'b': row['a'], 'ia': row['ib'], 'ib': row['ia'], 'd': -row['d'] if row['kind'] == 'on' else row['d']}
            for row in contacts.get((other, part), [])]


def _inserts(part, other, rows):
    """A fastener's axis in a hole together with its seat on the face round that hole: one insert mate, when both have a round rim there."""
    import numpy as np
    from mtstudio.kernel.mate_contacts import TURN, rim
    out = []
    for axis in rows:
        for seat in rows if axis['kind'] != 'on' else ():
            if seat['kind'] != 'on' or (seat['ia'], seat['ib']) != (axis['ia'], axis['ib']) or np.linalg.norm(np.cross(axis['d'], seat['d'])) > TURN * 2:
                continue
            own = rim(seat['a'], part.bodies[seat['ia']]['pose'], axis['p'], axis['d'])
            theirs = rim(seat['b'], other.bodies[seat['ib']]['pose'], axis['p'], axis['d'])
            if own and theirs:
                at = axis['p'] + axis['d'] * float(np.dot(seat['p'] - axis['p'], axis['d']))
                out.append({'kind': 'insert', 'p': at, 'd': axis['d'], 'area': seat['area'], 'a': seat['a'], 'b': seat['b'], 'ia': seat['ia'], 'ib': seat['ib'],
                            'rims': (own, theirs)})
    return out


# ---------------------------------------------------------------- which mates
def _mated_already(parts, record) -> set:
    """What the mates in the file hold, as far as a body says it: a part all of whose mates are faces or axes put together keeps the motion they
    leave; a part held by a joint, or in a way that is not told, is held as somebody made it. Returns the names of those: they are left alone."""
    import numpy as np
    alone, by_part = set(), {}
    for row in record['mates']:
        for name in row['parts']:
            by_part.setdefault(name, []).append(row)
    for name, rows in by_part.items():
        part = parts.get(name)
        if part is None:
            continue
        told = [item for body in part.bodies for item in body['mesh'].get('mated') or [] if item.get('free') in ('plane', 'line')]
        if len(told) != len(rows) or any(row['class'] != 'Geometry.Joints.Constrain' or not row['parent'] for row in rows):
            alone.add(name)
            continue
        for item in told:
            part.held.take('on' if item['free'] == 'plane' else 'in', np.array(item['at']), np.array(item['axis']) / np.linalg.norm(item['axis']))
        part.start = part.held.basis
    return alone


def _best(part, parts, contacts, towards):
    """(the contacts that hold the part to the ones in `towards`, best first; what is then held; how many contacts there were)."""
    rows = []
    for other in towards:
        seen = _seen_from(contacts, part.name, other)
        if part.fastener and seen:
            seen = seen + _inserts(part, parts[other], seen)
        rows += [{**row, 'part': part.name, 'parent': other} for row in seen]
    held, taken, rest = part.again(), [], rows
    while rest and held.left:
        parents = {row['parent'] for row in taken}
        gains = [(held.gain(row['kind'], row['p'], row['d']), row) for row in rest]
        gains = [item for item in gains if item[0]]
        if not gains:
            break
        gain, row = max(gains, key=lambda item: (item[1]['kind'] == 'insert', item[0], -ORDER[item[1]['kind']], item[1]['parent'] in parents, round(item[1]['area'] * 1e8)))
        held.take(row['kind'], row['p'], row['d'])
        taken.append({**row, 'gain': gain})
        rest = [other for _, other in gains if other is not row]
    return taken, held, sum(row['kind'] != 'insert' for row in rows)


def _choose(parts, contacts, record):
    """(the found mates in the order they are written, the fixed parts, the parts a group starts from, how many contacts only repeat the others, the
    parts left alone)."""
    alone = _mated_already(parts, record)
    near = {name: set() for name in parts}
    for a, b in contacts:
        near[a].add(b)
        near[b].add(a)
    towards = lambda name, ones: [other for other in ones if other in near[name] and other != name and not parts[other].fastener]
    fixed = [name for name in record['base'] if name in parts]
    parented = {row['parent'] for row in record['mates'] if row['parent']}
    mated = [name for row in record['mates'] for name in row['parts'] if name in parts]
    standing = list(dict.fromkeys([*fixed, *mated, *(name for name in parts if name in parented)]))
    order, repeats, bases = [], 0, []

    def give(name, found):
        nonlocal repeats
        taken, held, seen = found
        repeats += seen - sum(2 if row['kind'] == 'insert' else 1 for row in taken)
        parts[name].held = held
        order.extend(taken)
    for at, name in enumerate(list(standing)):      # mated in part: only towards the parts before it, so that no two hang on each other
        if name not in alone and name not in fixed and len(parts[name].start):
            give(name, _best(parts[name], parts, contacts, towards(name, standing[:at])))
    waiting, stale = {name: None for name in parts if name not in standing}, set(parts)
    while waiting:
        for name in stale & set(waiting):
            waiting[name] = _best(parts[name], parts, contacts, towards(name, standing))
        stale.clear()
        ready = [(len(found[1].basis), not parts[name].fastener, parts[name].size, name) for name, found in waiting.items() if found[0]]
        if ready:
            name = max(ready)[3]
            give(name, waiting[name])
        else:      # nothing left touches a standing part: the next group starts from the part the most others touch
            rest = [name for name in waiting if not parts[name].fastener] or list(waiting)
            name = max(rest, key=lambda item: (len(near[item] & set(waiting)), parts[item].size))
            bases.append(name)
        waiting.pop(name)
        standing.append(name)
        stale |= near[name]
    return order, fixed, bases, max(repeats, 0), alone


# ---------------------------------------------------------------- writing them
def _face_name(part, index, item) -> str | None:
    """The face as a line names it, the shortest certain way."""
    from mtstudio.kernel import named_faces as nf
    rows = nf.rows_of(part.bodies[index]['mesh'])
    row = next((one for one in rows if one['point'] == item['row']['point'] and one['role'] == item['row']['role']), None)
    if row is None:
        return None
    steps = row['steps'][0] if row['steps'] else ()
    tries = ([list(steps[:1])] if steps else []) + [[*steps[:1], row['role']], [*steps[:2], row['role']]]
    if len(part.bodies) == 1:
        for words in tries:
            fits = nf._matching(rows, tuple(words))
            if row in fits and nf._one_surface(fits):
                return '.'.join(words)
    words = next((words for words in tries[1:][::-1] if row in nf._matching(rows, tuple(words))), None)
    return words and '.'.join(words) + ' near (' + ', '.join(f'{round(value, 4) + 0.0:g} mm' for value in row['point']) + ')'


def _line(source, parts, row) -> str | None:
    """The mate as a line, or None when one of its faces cannot be named or one of its parts is held by a mate in the long form."""
    from mtstudio.studio.mate_line_text import _operand
    names = []
    for who, index, item in ((parts[row['part']], row['ia'], row['a']), (parts[row['parent']], row['ib'], row['b'])):
        operand = None if who.long else _operand(source, who.reference + ('[0]' if who.many else ''), None)
        face = operand and _face_name(who, index, item)
        if not face:
            return None
        names.append(f'{operand}.{face}')
    return f"mate {names[0]} {'on' if row['kind'] == 'on' else 'in'} {names[1]};"


def _own(part, index, point, way=None) -> str:
    """A point of a face (in the face's own coordinates) as the Pick a Constrain reads with its picks on the parts."""
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_mechanism import moves_of
    body = part.bodies[index]
    back = moves_of(body['mesh'])[0].Inverted().Multiplied(body['move'])
    q = gp_Pnt(*map(float, point)).Transformed(back)
    numbers = [q.X(), q.Y(), q.Z()]
    if way is not None:
        d = gp_Dir(*map(float, way)).Transformed(back)
        numbers += [d.X(), d.Y(), d.Z()]
    return 'Pick(' + ', '.join(f'{value + 0.0:.9g}' for value in numbers) + ')'


def _step(root, source, parts, row):
    """The mate as a Constrain step, through module.insert: (the file, its name)."""
    part, parent = parts[row['part']], parts[row['parent']]
    if row['kind'] == 'insert':
        picks, entity, kind = [_own(part, row['ia'], row['rims'][0]), _own(parent, row['ib'], row['rims'][1])], '"edge"', '"insert"'
    else:
        picks = [_own(who, index, [value / 1000 for value in item['row']['point']], item.get('n')) for who, index, item in ((part, row['ia'], row['a']), (parent, row['ib'], row['b']))]
        entity, kind = '"face"', '"coincident"' if row['kind'] == 'on' else '"concentric"'
    body = lambda who, index: who.reference + (f'[{index}]' if who.many else '')
    source, _, made = _sc().insert_module(root, source, {'class': 'Geometry.Joints.Constrain', 'separate': True, 'bindings': {
        'solid': body(part, row['ia']), 'parent': body(parent, row['ib']), 'kind': kind, 'fromPoint': picks[0], 'toPoint': picks[1],
        'fromEntity': entity, 'toEntity': entity, 'fromFrame': '"part"', 'toFrame': '"parent"'}})
    part.reference, part.long = f"{made['name']}.{'solids' if part.many else 'solid'}", True
    return source, made['name']


def _write(root, source, parts, order, base):
    """The file with these mates: (text, {name in the file: mate})."""
    from mtstudio.studio.assembly_mates import MATE
    from mtstudio.studio.mate_line_text import lines_of
    from mtstudio.studio.studio_document import FIXED, _store
    sc, names, by_part = _sc(), {}, {}
    kept = {name: part.reference for name, part in parts.items()}
    rows, had = sc._rows(source), set(lines_of(source))
    for part in parts.values():      # held by a mate in the long form already
        step = rows.get(part.reference.split('.')[0]) or {}
        part.long = bool(MATE.match(step.get('class') or '')) and not step.get('mate_line')
    if base:
        source = _store(source, FIXED, [base])
    waiting = []

    def flush(source):      # the lines in one go: each time the file is written it is read again from the top
        if waiting:
            indent = sc._indent(source, sc._rows(source))
            source = sc._append_line(source, sc._algorithm(source), f'\n{indent}'.join(waiting), indent)
            waiting.clear()
        return source
    for row in order:
        by_part.setdefault(row['part'], []).append(row)
    try:
        for mine in by_part.values():
            texts = [None if row['kind'] == 'insert' else _line(source, parts, row) for row in mine]
            for row, text in zip(mine, texts if all(texts) else [None] * len(mine)):
                row['text'] = text or ''
                if text:
                    waiting.append(text)
                else:
                    source, name = _step(root, flush(source), parts, row)
                    names[name] = row
        source = flush(source)
        lines = {source[slice(*item['span'])]: name for name, item in lines_of(source).items() if name not in had}
        names.update({lines[row['text']]: row for row in order if row['text'] in lines})
    finally:
        for name, reference in kept.items():
            parts[name].reference = reference
    return source, names


# ---------------------------------------------------------------- nothing may move
def _corners(mesh):
    import numpy as np
    rows = np.asarray(mesh.get('vertices') or [], float).reshape(-1, 3)
    return rows if len(rows) else np.asarray(mesh['bounds'], float).reshape(-1, 3)


def shifts(before, after) -> dict:
    """{id: how far the body is from where it stood (metres)}; a body that is not there any more is infinitely far."""
    import numpy as np
    out = {}
    for key, mesh in before.items():
        if key not in after:
            out[key] = float('inf')
            continue
        one, other = _corners(mesh), _corners(after[key])
        out[key] = float(np.sqrt(((one - other) ** 2).sum(1)).max()) if one.shape == other.shape else float(np.abs(np.array(mesh['bounds']) - np.array(after[key]['bounds'])).max())
    return out


def _proved(root, path, source, parts, order, base, before, said=()):
    """(the file with the mates that leave every body where it stood, those mates, the ones taken out [(mate, why)], the largest shift, new warnings)."""
    of_body = {body['mesh']['id']: name for name, part in parts.items() for body in part.bodies}
    order, out, tries = list(order), [], 0

    def drop(rows, why):
        for row in rows:
            order[:] = [other for other in order if other is not row]
            out.append((row, why))
    while order:
        tries += 1
        text, names = _write(root, source, parts, order, base)
        after, wrong, warnings = _built(root, path, text)
        if wrong:
            at = re.search(r'\.mt:(\d+):', wrong)      # the line of the file it stopped at, else the name of a mate in its words
            here = text.split('\n')[int(at[1]) - 1] if at and int(at[1]) <= text.count('\n') + 1 else ''
            told = [row for row in order if row['text'] and row['text'] in here] or [row for name, row in names.items() if re.search(rf'\b{re.escape(name)}\b', wrong)]
            if told or tries > ROUNDS:
                drop(told or list(order), wrong)
                continue
            good, bad = 0, len(order)      # the fault names no mate: halving finds the one after which the file does not build
            while bad - good > 1:
                middle = (good + bad) // 2
                if _built(root, path, _write(root, source, parts, order[:middle], base)[0])[1]:
                    bad = middle
                else:
                    good = middle
            drop([order[bad - 1]], wrong)
            continue
        moved = shifts(before, after)
        largest = max(moved.values(), default=0.0)
        if largest <= SHIFT:
            return text, order, out, largest, [line for line in warnings if line not in said]
        off = {of_body.get(key) for key, value in moved.items() if value > SHIFT}
        why = f'It would move a part {largest * 1000:.3g} mm'
        first = [name for name in off if name and not any(row['part'] == name and row['parent'] in off for row in order)]
        mine = [rows for rows in ([row for row in order if row['part'] == name] for name in first) if rows]
        if tries > ROUNDS or not mine:
            drop([row for row in order if row['part'] in off] or list(order), why)
        else:
            for rows in mine:      # its last mate first: the ones before it hold more
                drop([rows[-1]], why)
    return source, [], out, 0.0, []


# ---------------------------------------------------------------- the two commands
def look(root, path: str, source: str) -> dict:
    """Everything Find mates knows about this text of the file, kept for the next call."""
    key = (str(root), path, hashlib.sha1(source.encode('utf-8')).hexdigest())
    if key in _found:
        _found.move_to_end(key)
        return _found[key]
    start = time.perf_counter()
    meshes, wrong, said = _built(root, path, source)
    if wrong:
        raise ValueError(f'The assembly does not build, so its parts cannot be compared: {wrong}')
    built = time.perf_counter()
    parts, record, other = _parts(root, source, meshes)
    if len(parts) < 2:
        raise ValueError('Find mates needs an assembly with at least two parts')
    if len(parts) > LIMIT:
        raise ValueError(f'This assembly has {len(parts)} parts on one level and Find mates takes up to {LIMIT}: put parts that belong together in sub-assemblies first')
    contacts, compared = _contacts(parts)
    order, fixed, bases, repeats, alone = _choose(parts, contacts, record)
    chosen = time.perf_counter()
    base = bases[0] if bases and not fixed and order else None
    text, kept, dropped, largest, warnings = _proved(root, path, source, parts, order, base, meshes, said) if order else (source, [], [], 0.0, [])
    for number, row in enumerate(kept, 1):
        row['id'] = f'm{number}-{key[2][:6]}'      # of this text of the file: an older list is refused, not read as other mates
    found = {'parts': parts, 'record': record, 'other': other, 'order': kept, 'dropped': dropped, 'fixed': fixed, 'bases': bases, 'base': base, 'repeats': repeats,
             'alone': alone, 'compared': compared, 'shift': largest, 'before': meshes, 'said': said, 'text': text, 'warnings': warnings,
             'seconds': {'build': round(built - start, 2), 'compare': round(chosen - built, 2), 'check': round(time.perf_counter() - chosen, 2)}}
    _found[key] = found
    while len(_found) > 3:
        _found.popitem(last=False)
    return found


def _freedom(found, order) -> dict:
    """{part: (what it can still do with these mates, in how many ways)}."""
    out = {}
    for name, part in found['parts'].items():
        if name in found['alone']:
            out[name] = ('held by the mates it has', None)
        elif name in found['fixed'] or name == found['base']:
            out[name] = ('stays where it is', 0)
        else:
            held = part.again()
            for row in order:
                if row['part'] == name:
                    held.take(row['kind'], row['p'], row['d'])
            out[name] = (held.words(), held.left)
    return out


def _side(item) -> str:
    if 'r' in item:
        return 'hole' if item['inward'] else 'round face'
    return f"{item['row']['role']} face" if item['row']['role'] != 'side' else 'tilted face'


def find_mates(root, payload: dict) -> dict:
    """component.find_mates."""
    from mtstudio.studio.assembly_mates import part_name
    with _sc().one_library(Path(root)):
        found = look(Path(root), str(payload.get('source_path') or ''), payload['source'])
    freedom, parts = _freedom(found, found['order']), found['parts']
    mates = [{'id': row['id'], 'part': row['part'], 'parent': row['parent'], 'type': row['kind'], 'says': SAYS[row['kind']],
              'faces': [_side(row['a']), _side(row['b'])], 'takes': row['gain'], 'line': row['text']} for row in found['order']]
    inside = {part.cls: {'name': part_name(part.cls), 'source_path': part.path} for part in parts.values() if part.many and part.path.startswith('User Library/')}
    return {'mates': mates, 'parts': [{'name': part.name, 'part': part_name(part.cls), 'fastener': part.fastener, 'freedom': freedom[part.name][0], 'left': freedom[part.name][1],
                                       'mates': sum(row['part'] == part.name for row in found['order'])} for part in parts.values()],
            'base': found['base'] or '', 'fixed': found['fixed'], 'alone': sorted(found['alone']), 'other_bodies': found['other'], 'repeats': found['repeats'],
            'left_out': [{'part': row['part'], 'parent': row['parent'], 'says': SAYS[row['kind']], 'why': why} for row, why in found['dropped']],
            'compared': found['compared'], 'largest_shift_mm': round(found['shift'] * 1000, 6), 'seconds': found['seconds'], 'warnings': found['warnings'][:20],
            'inside': list(inside.values())}


def add_found_mates(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.add_found_mates."""
    with _sc().one_library(Path(root)):
        return _added(Path(root), source, params)


def _added(root, source, params):
    path = str(params.get('source_path') or '')
    found = look(root, path, source)
    if not found['order']:
        raise ValueError('No mates were found for the parts of this assembly, so there is nothing to add')
    asked, known = params.get('mates'), {row['id'] for row in found['order']}
    if asked is not None:
        asked = [asked] if isinstance(asked, str) else list(asked)
        strange = [item for item in asked if item not in known]
        if strange:
            raise ValueError(f'There is no found mate {strange[0]}. If the assembly has changed since, run Find mates again')
        if not asked:
            raise ValueError('Tick at least one mate')
    order = [row for row in found['order'] if asked is None or row['id'] in asked]
    text, dropped, largest = found['text'], [], found['shift']
    if len(order) < len(found['order']):
        text, order, dropped, largest, _ = _proved(root, path, source, found['parts'], order, found['base'], found['before'], found['said'])
        if not order:
            raise ValueError(f'None of the ticked mates could be written without moving a part. {dropped[0][1]}')
    count = len(order)
    said = f"Added {count} mate{'s' if count != 1 else ''}. No part moved" + (f". {found['base']} is fixed in place" if found['base'] else '')
    if dropped:
        said += f". {len(dropped)} {'was' if len(dropped) == 1 else 'were'} left out: {dropped[0][1]}"
    return text, said, {'added': count, 'left_out': len(dropped), 'largest_shift_mm': round(largest * 1000, 6),
                        'freedom': {name: words for name, (words, _) in _freedom(found, order).items()}}


READ_COMMANDS = {'component.find_mates': ('Find mates: the fewest mates that hold the parts where they stand, from shared axes and touching faces; nothing is changed',
                                          '', find_mates)}
EDIT_COMMANDS = {'component.add_found_mates': ('Write the mates Find mates found; no part moves', 'mates?: the ids ticked (all without it)', add_found_mates)}
