"""Deleting a part that another part follows (Geometry.Assembly.PartLink) or meets from inside a sub-assembly (Geometry.Assembly.MateInside): the link goes,
and the follower keeps the place it has now as a fixed copy. Without this the delete asked to take the follower with it."""
from __future__ import annotations

from mtstudio.studio.assembly_levels import _sc, set_bindings, words_read

LINK, INSIDE = 'Geometry.Assembly.PartLink', 'Geometry.Assembly.MateInside'


def _number(value) -> str:
    return f'{round(float(value), 12) + 0.0:.12g}'


def _fixed(root, path, source, name, port, cls) -> str | None:
    """What the input is now, as it is typed; None when this file cannot be built: the value the part's own file keeps then stays."""
    from mtstudio.studio.part_links import _values, written
    try:
        value = _values(root, path, source)[(name, port)] if path else None
    except (ValueError, KeyError):
        value = None
    if not value:
        return None
    return written('List<Point>', value) if cls == LINK else '[' + ', '.join(_number(item) for item in value) + ']'


def part_goes(root, source, name) -> bool:
    """Whether `name` is a part or a sub-assembly: a mate or a feature in the middle hands its readers on instead."""
    from mtstudio.studio.assembly_mates import is_component
    if LINK not in source and INSIDE not in source:
        return False
    row = next((row for row in _sc().list_modules(source) if row['name'] == name), None)
    return bool(row and row.get('class') and is_component(row))


def links_given_up(root, source: str, name: str, *, path: str = '', readers: bool = False) -> tuple[str, list[dict]]:
    """(the file without the links that read `name`, [{name, input, reads}] of the inputs that are a fixed copy now). `readers`: what reads `name` goes too,
    so the links that read that as well. `path`: the assembly's file, to build the values of now; without it only the links are taken out."""
    from mtstudio.studio.part_levels import _without
    from mtstudio.studio.part_links import _frozen, _keep
    sc, kept, going = _sc(), [], {name}
    while True:
        rows = sc._rows(source)
        steps = [key for key, row in rows.items() if row.get('class') in (LINK, INSIDE) and key not in going and set(words_read(source, row)) & going]
        if not steps:
            more = set(sc._dependants(source, name, rows)) if readers else set()
            if more <= going:
                return source, kept
            going |= more
            continue
        step, cls = steps[0], rows[steps[0]]['class']
        reads = next(iter(sorted(set(words_read(source, rows[step])) & going)))
        out = 'points' if cls == LINK else 'start'
        users = [(key, port) for key, row in rows.items() for port, span in (row.get('binding_spans') or {}).items() if source[slice(*span)].strip() == f'{step}.{out}']
        frozen = {key: text for key, text in _frozen(source).items() if text.strip() == f'{step}.{out}'}
        changed = source
        for user, port in users:
            changed = set_bindings(changed, user, {port: _fixed(root, path, source, user, port, cls) if user not in going else None})
        if frozen:      # a frozen input has its value already; it has nothing left to thaw to
            changed = _keep(changed, {key: text for key, text in _frozen(changed).items() if key not in frozen})
        kept += [{'name': user, 'input': port, 'reads': reads} for user, port in [*users, *frozen] if user not in going]
        if any(step in words_read(changed, row) for key, row in sc._rows(changed).items() if key != step):
            going.add(step)      # something else reads it: the delete itself says what
            continue
        source = _without(changed, [step])


def said(kept) -> str:
    """One sentence for what stays, or ''."""
    if not kept:
        return ''
    names = ', '.join(f'{row["name"]}.{row["input"]}' for row in kept)
    return f'{names} {"keeps its place" if len(kept) == 1 else "keep their places"} as a fixed copy'
