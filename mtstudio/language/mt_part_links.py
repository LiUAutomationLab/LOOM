"""Links from a part to its neighbours in an assembly (gap audit 2026-12-13: AS-011, SK-135, DM-134): the rows of a file with Geometry.Assembly.PartLink steps,
joined for the build.

    module Geometry.Assembly.PartLink link_1;
    link_1.part = arm.solid;                        the part that follows, where its mates put it
    link_1.neighbour = plate.solid;                 what it follows
    link_1.faces = ["box.top", "box.right"];        the edge between two faces of the neighbour
    module Asm.Arm arm;
    arm.plateEdge = link_1.points;                  the edge in the part's own coordinates

Read plainly that goes round: the link asks where the part is, the mates ask for the shape of the part, and the shape asks the link. So the link reads
the part as it is without its links (their inputs at the values the part's own file keeps), put in place by the same mates. `wire` writes those free
copies into the build; nothing of them is drawn. The link is then worked out once more from the finished parts (the `_check` row): when the part stands
somewhere else than its free copy, its place does depend on the link, and the build says so instead of showing a wrong place."""
from __future__ import annotations

import re
from copy import deepcopy

CLASS = 'Geometry.Assembly.PartLink'
INSIDE = 'Geometry.Assembly.MateInside'      # a mate of this file that moves a part inside a sub-assembly: the same knot (kernel/ops/mate_inside.py)
GIVES = {CLASS: 'points', INSIDE: 'start'}


def _refs(value, out=None):
    """The reference nodes in a value."""
    out = [] if out is None else out
    if isinstance(value, dict):
        if value.get('kind') == 'ref' and value.get('path'):
            out.append(value)
        for item in value.values():
            _refs(item, out)
    elif isinstance(value, list):
        for item in value:
            _refs(item, out)
    return out


def _at(node):
    return 1 if node['path'][0] == 'algorithm' and len(node['path']) > 1 else 0


def _named(node):
    return node['path'][_at(node)]


MOVER = re.compile(r'^Geometry\.(?:Assembly\.MateSolids?|Joints\.(?!JointOrigin$|JointPosition$|OriginPoint$|ContactSet$|MotionTrace$|MotionLink$)\w+|'
                   r'Operations\.(?:TranslateSolid|RotateSolid|PlaceSolids?|MoveCopy|MoveSolid|TransformSolid|PositionSolid)\w*)$')      # studio/assembly_mates.py MATE, PLACEMENT


def _stand(program, link, port) -> None:
    """The link reads a body: it is followed on through the mates and moves written for it since, so a mate added later is not missed."""
    value, seen, took, gave = link['bindings'].get(port), set(), 'solid', 'solid'
    if isinstance(value, dict) and value.get('kind') == 'index':      # one body of a sub-assembly
        value, took, gave = value.get('object'), 'solids', 'solids'
    while isinstance(value, dict) and value.get('kind') == 'ref':
        here = [_named(value), *value['path'][_at(value) + 1:]]
        mover = next((row for row in program if row.get('kind') == 'module' and row['id'] not in seen and MOVER.match(row.get('class') or '')
                      and isinstance(held := row['bindings'].get(took), dict) and held.get('kind') == 'ref' and [_named(held), *held['path'][_at(held) + 1:]] == here), None)
        if mover is None:
            return
        seen.add(mover['id'])
        value['path'] = [*value['path'][:_at(value)], mover['id'], gave]


def _part_of(rows, value):
    """The part a body belongs to: back through the mates and moves that place it."""
    seen = set()
    while isinstance(value, dict):
        if value.get('kind') == 'index':
            value = value.get('object')
            continue
        if value.get('kind') != 'ref' or _named(value) in seen:
            return None
        name = _named(value)
        seen.add(name)
        row = rows.get(name) or {}
        held = (row.get('bindings') or {}).get('solid') or (row.get('bindings') or {}).get('solids')
        if not MOVER.match(row.get('class') or '') or held is None:
            return name
        value = held
    return None


def _no_ring(links, rows) -> None:
    """Parts that follow each other, directly or through others, are refused: every value they have now would hold itself up, and nothing says which leads."""
    follows = {}
    for link in links:
        if link['class'] == CLASS:
            values = link['bindings']
            read = _part_of(rows, values.get('neighbour')) or next((_named(node) for port in ('point', 'line', 'plane') for node in _refs(values.get(port))), None)
            for name, row in rows.items():
                if read and any(_named(node) == link['id'] for node in _refs(row.get('bindings') or {})):
                    follows.setdefault(name, []).append(read)

    def walk(trail):
        for name in follows.get(trail[-1], ()):
            if name in trail:
                return [*trail[trail.index(name):], name]
            found = walk([*trail, name])
            if found:
                return found
        return None
    for start in follows:
        ring = walk([start])
        if ring:
            from mtstudio.language.kg2_methods import MTParseError
            said = ', and '.join(f'{a} follows {b}' for a, b in zip(ring, ring[1:]))
            raise MTParseError(f'{said}. Parts cannot follow each other round: leave out or break one of these links')


def wire(program) -> None:
    """`program` is changed in place; a file without links is left alone."""
    links = [row for row in program if row.get('kind') == 'module' and row.get('class') in GIVES and row.get('id')]
    if not links:
        return
    read = {_named(node) for row in program for node in _refs({key: item for key, item in row.items() if key != 'target'})}
    program[:] = [row for row in program if not any(row is link for link in links) or row['id'] in read]      # a frozen or broken link is not worked out
    links = [row for row in links if row['id'] in read]
    _no_ring(links, {row['id']: row for row in program if row.get('id')})
    for link in links:
        for port in ('part', 'neighbour', 'onto'):
            _stand(program, link, port)
    from mtstudio.language.kg2_methods import MTParseError
    rows = {row['id']: row for row in program if row.get('id')}
    reads = {name: {_named(node) for node in _refs({key: item for key, item in row.items() if key != 'target'})} & set(rows) for name, row in rows.items()}
    link_names = {row['id'] for row in links}
    followers = {name: {other for other, read in reads.items() if name in read and other not in link_names} for name in link_names}
    taken, made, under = set(rows), {}, {}

    def reach(name):
        if name not in under:
            seen, todo = set(), [name]
            while todo:
                here = todo.pop()
                if here not in seen:
                    seen.add(here)
                    todo += reads[here]
            under[name] = seen
        return under[name]

    def fresh(name):
        number = 1
        while (word := f'{name}_free' + (str(number) if number > 1 else '')) in taken:
            number += 1
        taken.add(word)
        return word

    def free(name, without, above=()):
        """The step to read instead of `name`, for a link that must not depend on the links of the parts in `without`."""
        if not reach(name) & without:
            return name
        key = (name, without)
        if key in made:
            return made[key]
        if key in above:
            raise MTParseError(f'{name} is placed by itself: its mates go round')
        if rows[name].get('kind') != 'module':
            raise MTParseError(f'{name} stands between a part and its own link: link to the part itself')
        row = deepcopy(rows[name])
        row['id'] = fresh(name)
        row.pop('mate_line', None)
        if name in without:
            row['bindings'] = {port: value for port, value in row['bindings'].items() if not {_named(node) for node in _refs(value)} & link_names}
        inner = without | followers[name] if name in link_names else without
        swap(row, inner, (*above, key))
        made[key] = row['id']
        program.append(row)
        return row['id']

    def swap(row, without, above=()):
        for value in row['bindings'].values():
            for node in _refs(value):
                if _named(node) in rows:
                    node['path'][_at(node)] = free(_named(node), without, above)

    for link in links:
        label = {'kind': 'string', 'value': link['id']}
        link['bindings'].setdefault('label', label)
        whole = deepcopy(link)
        swap(link, frozenset(followers[link['id']]))
        if link['bindings'] != whole['bindings']:
            whole['id'] = link['id'] + '_check'
            while whole['id'] in taken:
                whole['id'] += '_'
            taken.add(whole['id'])
            if link['class'] == INSIDE:
                whole['bindings']['check'] = {'kind': 'boolean', 'value': True}
                whole['bindings']['drawn'] = deepcopy(link['bindings']['part'])      # the part before this mate moved it: its faces have their names there
            else:
                node = next(_refs(value)[0] for value in whole['bindings'].values() if _refs(value))
                whole['bindings']['given'] = {'kind': 'ref', 'path': [*node['path'][:_at(node)], link['id'], 'points']}
            program.append(whole)
