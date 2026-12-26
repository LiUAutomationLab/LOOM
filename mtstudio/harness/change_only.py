"""'Change only this': the parts one job may touch, held by code (Chat agent plan, step 2).

The reverse of the protected values (protected.py): nothing may change but the marked parts. A job carries the names of their steps; every edit of its draft
is compared with the draft it started from, and one that reaches outside is refused before it lands, with the name of what it would have changed.

What belongs to a part, read from the MT text (`scope`):
- its own step, and the steps whose solid it is made from (a hollow cup: the outer and the inner cylinder), unless another part is made from them too:
  four legs from one leg part means changing that one changes all four;
- the sketches, points and curves that only those steps read;
- a parameter that only those steps read;
- everything the job adds. A step it puts after the part (a fillet) becomes the part, so the outputs and steps that read the part may be moved to it.

The text cannot say everything (a mate moves its neighbours), so the bodies are compared too, before and after (`compare`): one that changed its size,
volume or place and is not made from the marked part is told to the person.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

REFERENCE = re.compile(r'(?<![\w.])(?:(?:steps|algorithm)\.)?([A-Za-z_]\w*)\.([A-Za-z_]\w*)')
INPUT = re.compile(r'(?<![\w.])(?:inputs|parameters|configuration)\.([A-Za-z_]\w*)')
OUTPUT = re.compile(r'^[ \t]*output\s+[\w.<>, ]+?\s+([A-Za-z_]\w*)\s+source\s+([^;]+);', re.M)
SOLID_PORTS = re.compile(r'(solids?|bod(y|ies)|members)$', re.I)
BESIDE = {'parent', 'parents', 'against', 'neighbour', 'neighbours', 'target', 'reference', 'upTo'}   # inputs that read another part without being made from it
MOVED_MM = 0.001
VOLUME = 1e-6


def _modules(source: str) -> dict:
    from mtstudio.studio.studio_commands import list_modules
    return {row['name']: row for row in list_modules(source)}


def _reads(row: dict, names) -> list[tuple[str, str, str]]:
    """(the input, the step it reads, the port) for every reference of one step."""
    return [(port, name, end) for port, text in (row.get('bindings') or {}).items() for name, end in REFERENCE.findall(re.sub(r'"[^"]*"', '', str(text))) if name in names]


def _made_from(rows: dict) -> dict:
    """{step: the steps whose solid it is made from}."""
    return {name: {other for port, other, end in _reads(row, rows) if SOLID_PORTS.search(end) and port not in BESIDE and other != name} for name, row in rows.items()}


def _reach(start, links: dict) -> set:
    found, todo = set(), list(start)
    while todo:
        name = todo.pop()
        if name not in found:
            found.add(name)
            todo.extend(links.get(name, ()))
    return found


def named(parts) -> list[dict]:
    """The marked parts as [{'name', 'feature'}]: `feature` limits the job to that one step of a part drawn as a single body (a hole, not its plate)."""
    out = []
    for part in parts if isinstance(parts, list) else []:
        row = {'name': part, 'feature': False} if isinstance(part, str) else {'name': str(part.get('name') or ''), 'feature': part.get('feature') is True} if isinstance(part, dict) else {}
        if not re.fullmatch(r'[A-Za-z_]\w*', row.get('name', '')):
            raise ValueError('"Change only this" names the steps of the open model')
        if row not in out:
            out.append(row)
    return out[:6]


def names(parts) -> str:
    return ', '.join(row['name'] for row in named(parts))


def scope(source: str, parts) -> dict:
    """{'steps', 'parameters', 'shared': {step or parameter: the steps outside that use it too}, 'known'} of the marked parts."""
    parts, rows = named(parts), _modules(source)
    made = _made_from(rows)
    into: dict = {}
    for name, others in made.items():
        for other in others:
            into.setdefault(other, set()).add(name)
    marked = {row['name'] for row in parts if row['name'] in rows}
    chain = marked | _reach([row['name'] for row in parts if not row['feature'] and row['name'] in rows], made)
    below = _reach(marked, into)      # what stands on the marked part: made from it, not a second user of its material
    shared, steps = {}, set(marked)
    for name in chain - marked:
        outside = _reach([name], into) - chain - below
        if outside:
            shared[name] = sorted(outside)
        else:
            steps.add(name)
    readers: dict = {}
    for name, row in rows.items():
        for _, other, _ in _reads(row, rows):
            readers.setdefault(other, set()).add(name)
        for used in INPUT.findall(' '.join(str(text) for text in (row.get('bindings') or {}).values())):
            readers.setdefault(f'inputs.{used}', set()).add(name)
    for _, text in OUTPUT.findall(source):   # an output that gives a size or a point out
        for used in INPUT.findall(text):
            readers.setdefault(f'inputs.{used}', set())
    grown = True
    while grown:      # the sketches, points and curves that only these steps read
        grown = False
        for name in rows:
            if name not in steps and name not in chain and readers.get(name) and readers[name] <= steps:
                steps.add(name)
                grown = True
    for name in rows:
        if name not in steps and name not in shared and name not in into and readers.get(name, set()) & steps:
            shared[name] = sorted(readers[name] - steps)
    from mtstudio.studio.studio_commands import list_parameters
    free, used_by = set(), {}
    for row in list_parameters(source):   # a parameter may read another
        for other in re.findall(r'[A-Za-z_]\w*', re.sub(r'"[^"]*"', '', str(row.get('default') or ''))):
            if other != row['name']:
                used_by.setdefault(other, set()).add(row['name'])
    for name in [key[7:] for key in readers if key.startswith('inputs.')]:
        users = readers[f'inputs.{name}']
        if users and users <= steps and not used_by.get(name):
            free.add(name)
        elif users & steps:
            shared[name] = sorted(users - steps) + sorted(used_by.get(name, ()))
    return {'steps': steps, 'parameters': free, 'shared': shared, 'known': marked}


def _same_place(before, after, steps: set, new: set) -> bool:
    """The text reads the same but for a step of the part standing where another did: a reader of the part moved on to the fillet after it."""
    def shape(text):
        return re.sub(r'\s+', '', REFERENCE.sub(lambda found: '<part>' if found[1] in steps or found[1] in new else found[0], str(text or '')))
    return before is not None and after is not None and '<part>' in shape(before) and shape(before) == shape(after)


def outside(diff: dict, source: str, parts, held: dict | None = None) -> list[dict]:
    """What a model diff changes outside the marked parts of the draft it started from (`source`): [{'what', 'change', 'with'}]."""
    held = held or scope(source, parts)
    steps, parameters = held['steps'], held['parameters']
    new = {row['symbol'].split('.')[1] for row in diff.get('added', []) if row.get('kind') == 'Module' and row['symbol'].count('.') >= 1}
    found: dict = {}

    def note(name, change):
        found.setdefault(name, {'what': name, 'change': change, 'with': held['shared'].get(name, [])})

    def look(path, change, before=None, after=None):
        section, _, rest = path.partition('.')
        name = rest.split('.')[0]
        if section in ('algorithm', 'steps'):
            if name not in steps and name not in new and not name.startswith('@') and not _same_place(before, after, steps, new):
                note(name, change)
        elif section in ('configuration', 'parameters'):
            if name not in parameters:
                note(name, change)
        elif section in ('methodSignature', 'outputs') and change != 'added' and not _same_place(before, after, steps, new):
            note(name, change)
    for row in diff.get('removed', []):
        look(row['symbol'], 'removed')
    for row in diff.get('changed', []):
        fields = {field['field']: field for field in row['fields']}
        if set(fields) <= {'display_name'}:
            continue
        text = fields.get('expression_text') or {}
        look(row['symbol'], 'changed', text.get('before'), text.get('after'))
    for row in diff.get('bindings', []):
        look(row['slot'], 'changed', row.get('before'), row.get('after'))
    return list(found.values())


def message(found: list[dict], parts) -> str:
    first = found[0]
    also = f', which {_few(first["with"])} {"uses" if len(first["with"]) == 1 else "use"} too' if first['with'] else ''
    return (f'Only {names(parts)} may change, and this would change {first["what"]}{also}'
            + (f' (and {_few([row["what"] for row in found[1:]])})' if len(found) > 1 else '') + '.')


HINT = ('That step was not made. Change the marked part itself: a value written on its own step touches nothing else. If the job cannot be done without the other '
        'part, stop and say which part must change too and why.')


def _few(names, limit=3) -> str:
    names = list(names)
    return ', '.join(names[:limit]) + (f' and {len(names) - limit} more' if len(names) > limit else '')


class Lock:
    """The marked parts of one file, kept on its draft (Draft.only): every way an edit lands goes through Draft.apply, which asks `refuse`."""

    def __init__(self, root, source_path: str, base: str, parts):
        self.root, self.source_path, self.base, self.parts = Path(root), source_path, base, named(parts)
        self.held = scope(base, self.parts)
        if not self.held['known']:
            raise ValueError(f'{names(self.parts)} is not in {source_path.rsplit("/", 1)[-1]} any more: mark the part again.')

    def refuse(self, source: str) -> str:
        """Why this text may not be the draft's; '' when it changes nothing outside."""
        from mtstudio.studio.studio_versions import semantic_diff
        found = outside(semantic_diff(self.root, self.source_path, self.base, source), self.base, self.parts, self.held)
        return message(found, self.parts) if found else ''


class Elsewhere:
    """The lock on another file of the same job. Only the file that makes a marked part may change, and only when that part is its one user here."""

    def __init__(self, lock: Lock, source_path: str):
        self.why = ''
        rows = _modules(lock.base)
        stem = Path(source_path).stem
        users = [name for name, row in rows.items() if str(row.get('class') or '').rsplit('.', 1)[-1] == stem]
        if not users:
            self.why = f'Only {names(lock.parts)} may change, and {stem} is another file.'
        elif not set(users) <= lock.held['steps']:
            others = [name for name in users if name not in lock.held['steps']]
            self.why = f'Only {names(lock.parts)} may change, and {_few(others)} {"is" if len(others) == 1 else "are"} made from {stem} too.'

    def refuse(self, source: str) -> str:
        return self.why


def hold(context, draft):
    """Puts the job's lock on a draft it works on (draft_tools._draft calls this for every tool). Nothing when the job is free to change anything."""
    wanted = context.state.get('only')
    if not wanted or getattr(draft, 'kind', 'model') != 'model' or getattr(draft, 'only', None) is not None:
        return draft
    lock = wanted.get('lock')
    if draft.source_path == wanted['source_path']:
        draft.only = lock or Lock(context.root, draft.source_path, draft.base, wanted['parts'])
        wanted['lock'] = draft.only
    elif lock is not None:
        draft.only = Elsewhere(lock, draft.source_path)
    return draft


# ---- the bodies, before and after -------------------------------------------------------------------------------------------------------------

def bodies(root, source_path: str, source: str) -> dict:
    """{body id: {'name', 'volume' (mm3), 'low', 'high' (mm)}} of one build."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    result = evaluate_library_workspace(Path(root), {'source_path': source_path, 'source': source})
    found = {}
    for mesh in (result.get('wireframe') or {}).get('meshes') or []:
        if not isinstance(mesh, dict) or not mesh.get('bounds') or len(mesh['bounds']) != 6:
            continue
        box = [value * 1000 for value in mesh['bounds']]
        found[mesh['id']] = {'name': str(mesh['id']).rsplit('.', 1)[-1], 'volume': float(mesh.get('volume') or 0) * 1e9, 'low': box[:3], 'high': box[3:]}
    return found


def own_bodies(source: str, parts, ids) -> set:
    """The bodies made from the marked parts: by the output that gives them out."""
    rows = _modules(source)
    made, marked = _made_from(rows), {row['name'] for row in named(parts)}
    outputs = {name for name, text in OUTPUT.findall(source) if marked & _reach([step for step, _ in REFERENCE.findall(text) if step in rows], made)}
    return {body for body in ids if re.sub(r'\[\d+\]$', '', str(body).rsplit('.', 1)[-1]) in outputs}


def compare(before: dict, after: dict, own=()) -> list[str]:
    """What happened to the bodies that are not the marked part's, a line each: 'leg2 moved 3 mm', 'seat changed size (400 x 420 x 60 to 400 x 420 x 66 mm)'."""
    lines = []
    for body, was in before.items():
        if body in own:
            continue
        now = after.get(body)
        if now is None:
            lines.append(f'{was["name"]} is gone')
            continue
        size_was, size_now = ([high - low for low, high in zip(row['low'], row['high'])] for row in (was, now))
        moved = max(math.dist(was['low'], now['low']), math.dist(was['high'], now['high']))
        if any(abs(a - b) > MOVED_MM for a, b in zip(size_was, size_now)):
            lines.append(f'{was["name"]} changed size ({_size(size_was)} to {_size(size_now)} mm)')
        elif abs(was['volume'] - now['volume']) > VOLUME * max(was['volume'], 1.0):
            lines.append(f'{was["name"]} changed volume ({was["volume"]:.0f} to {now["volume"]:.0f} mm3)')
        elif moved > MOVED_MM:
            lines.append(f'{was["name"]} moved {math.dist(was["low"], now["low"]):.4g} mm')
    lines += [f'{row["name"]} is new' for body, row in after.items() if body not in before and body not in own]
    return lines


def _size(values) -> str:
    return ' x '.join(f'{value:.4g}' for value in values)


def others_changed(root, source_path: str, before: str, after: str, parts) -> list[str]:
    """Builds both texts and compares every body that is not the marked part's."""
    was, now = bodies(root, source_path, before), bodies(root, source_path, after)
    own = own_bodies(before, parts, was) | own_bodies(after, parts, now)
    return compare(was, now, own)


def guard(lines: list[str], parts) -> dict:
    return {'level': 'warn', 'code': 'other-parts-changed', 'message': f'You asked to change only {names(parts)}. Also changed: {_few(lines, 6)}.', 'bodies': lines}
