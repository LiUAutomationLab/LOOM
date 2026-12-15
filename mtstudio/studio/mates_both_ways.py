"""Commands that rewrite mates work on the long form (`module Geometry.Joints.Constrain m; m.solid = ...`); a file may say them as lines
(`mate pin.bottom on plate.top`, language/mt_mate_lines). opened() gives the file with its lines in the long form, closed() writes the ones that
were lines as lines again, and new ones too when the file uses lines. A mate that a line cannot say for certain stays in the long form."""
from __future__ import annotations


def opened(source: str, root=None, path: str = '', names_stay: str = '') -> str:
    """root, path: the faces on a part of a sub-assembly (`subA.top.box.top`) become clicks, as that name does not go with the part to another level.
    names_stay 'parts': a face on a plain part keeps its name (and with 'moved' every face of the part a mate moves); a click is a place in this assembly, so it misses the face when the part stands elsewhere in its new file."""
    from mtstudio.studio.mate_line_text import lines_of, long_form
    names = list(lines_of(source))
    if not names:
        return source
    source = long_form(source, names)
    if root is None:
        return source
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_levels import is_subassembly, set_bindings
    from mtstudio.studio.fixed_base import part_behind
    from mtstudio.studio.part_snap import pick

    def plain(name, port) -> bool:
        row = sc._row(source, name)
        part = part_behind(source, sc.source_binding(source, row, 'parent' if port == 'toPoint' else 'solid') or sc.source_binding(source, row, 'solids'))
        try:
            return bool(part) and not is_subassembly(root, source, part)
        except ValueError:      # a part, not a sub-assembly
            return True
    for name in names:
        for port, many in (('toPoint', 'parents'), ('fromPoint', 'solids')):
            row = sc._row(source, name)
            if many in row['binding_spans'] and port in row['binding_spans'] and not (names_stay and (names_stay == 'moved' and port == 'fromPoint' or plain(name, port))) and (place := named_place(root, path, source, name, port)):
                source = set_bindings(source, name, {port: pick(*place)})
        if 'parents' in sc._row(source, name)['binding_spans'] and not (names_stay and plain(name, 'toPoint')):
            source = set_bindings(source, name, {'parents': None})
    return source


def closed(root, path: str, before: str, changed: str, always: bool = False, how: dict | None = None) -> str:
    """`changed` with its mates as lines, when `before` (the file as it was; '' for a new one) had lines. how: {mate: on or in}, as its line said it."""
    from mtstudio.studio.mate_line_text import WORD, as_line, is_line, lines_of
    from mtstudio.studio.studio_commands import _rows
    if changed == before or not (always or lines_of(before)):
        return changed
    kept = {name for name, row in (_rows(before) if before else {}).items() if not is_line(row)}      # a mate written in the long form by hand stays so
    for name, row in sorted(_rows(changed).items(), key=lambda item: item[1]['span'][0]):
        if row['class'] not in WORD or is_line(row) or name in kept:
            continue
        try:
            changed = as_line(root, path, changed, name, (how or {}).get(name, '')) or changed
        except (ValueError, KeyError, RuntimeError, TypeError):
            continue
    return changed


FACE = r'^\s*Face\(\s*"([^"]*)"\s*(?:,\s*(.*))?\)\s*$'


def named_place(root, path: str, source: str, mate: str, port: str = 'toPoint') -> tuple[list, list] | None:
    """(point, way) in metres of a face a mate names (`Face("box.top")`), where its part stands; None when the mate does not name one."""
    import re
    from mtstudio.kernel.named_faces import find
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import bodies_of
    row = sc._row(source, mate)
    said = re.match(FACE, sc.source_binding(source, row, port) or '')
    if not said:
        return None
    body, kind = sc.source_binding(source, row, 'parent' if port == 'toPoint' else 'solid'), 'Solid'
    if not body and port == 'fromPoint':      # a line that moves a Component names its whole list (`lid.parts`), not one body
        body, kind = sc.source_binding(source, row, 'solids'), 'List<Solid>'
        if body.startswith('['):
            body, kind = body.strip('[] ').split(',')[0].strip(), 'Solid'
    near = [float(value) / 1000 for value in re.findall(r'(-?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*mm', said[2] or '')][:3]
    found, unclear = None, None
    for _, mesh in bodies_of(root, path, source, body, kind):
        try:
            found = found or find(mesh, said[1], near if len(near) == 3 else None)
        except ValueError as error:      # this body has two such faces; another one of the part may have the one that is meant
            unclear = unclear or error
    if not found and unclear:
        raise unclear
    if not found or found.get('d') is None:
        raise ValueError(f'{mate}: {said[1]} is not found on {body.split(".")[0]}')
    return list(found['p']), list(found['d'])


def with_clicks(root, path: str, source: str, ports: tuple = ('toPoint',), part: str = '') -> str:
    """The file with the faces its mates are on (`toPoint = Face(...)`) written as clicks: a click can be moved to the next hole, a name cannot.
    part: only the faces that are on this part."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_levels import set_bindings
    from mtstudio.studio.fixed_base import part_behind
    from mtstudio.studio.part_snap import pick
    for name, row in sc._rows(source).items():
        for port in ports:
            body, frame = ('parent', 'toFrame') if port == 'toPoint' else ('solid', 'fromFrame')
            if not row['class'].startswith('Geometry.Joints.') or port not in row.get('binding_spans', {}):
                continue
            if part and part_behind(source, sc.source_binding(source, sc._row(source, name), body)) != part:
                continue
            if place := named_place(root, path, source, name, port):
                source = set_bindings(source, name, {port: pick(*place), frame: '"world"' if frame in row['binding_spans'] else None})
    return source
