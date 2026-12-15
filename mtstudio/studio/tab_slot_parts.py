"""A tab and slot joint of an assembly written into the two part files (gap audit TR-048, 2026-12-14).

Tab and slot used in an assembly cuts the placed parts there, so the part files, their flat patterns and their drawings do not have the tabs. This
command takes such a step, works out where its tabs and slots are in each part's own coordinates, writes them into the two files as one step each
(TabsAndSlotsAtPoints), and takes the step out of the assembly. The places are plain numbers: they do not follow when the other part changes later.

  component.tab_slot   edit, assembly {name, everywhere?}: the files are put back when a part would stand elsewhere or come out different."""
from __future__ import annotations

import re

CLASS, WRITES = 'Geometry.SheetMetal.TabAndSlot', 'Geometry.SheetMetal.TabsAndSlotsAtPoints'
MM3 = 1e9


def _mm(value: float) -> str:
    return f'{round(1000 * value, 7) + 0.0:.10g} mm'


def _point(p) -> str:
    return '{ coordinates: [' + ', '.join(_mm(c) for c in p) + '] }'


def _joint(wire, name) -> dict:
    """What the step was built from, in the assembly: {tab side spec, slot side spec}."""
    for entry in wire.get('program_trace') or []:
        parts = str(entry.get('instance_path') or '').split('.')
        if len(parts) == 2 and parts[1] == name:
            out = entry.get('outputs') or {}
            return {port: out[port] for port in ('tabPart', 'slotPart')}
    raise ValueError(f'{name} is not built in this assembly, so there is nothing to write into the parts')


def _under(spec) -> dict:
    """The joint's own spec, under the moves a later mate may have put on it."""
    while isinstance(spec, dict) and spec.get('op') != 'p36_tab_slot' and 'base' in spec:
        spec = spec['base']
    if not isinstance(spec, dict) or spec.get('op') != 'p36_tab_slot':
        raise ValueError('The joint is changed by a later step. Write it into the parts before that step is made')
    return spec


def _step(boxes, spec, side, back) -> dict:
    """The inputs of TabsAndSlotsAtPoints for these boxes, moved by `back` into the part's own coordinates."""
    import numpy as np
    from mtstudio.kernel.geometry_mechanism import _matrix
    m = np.asarray([list(row)[:4] for row in _matrix(back)[:3]], float)
    turn, place = (lambda v: m[:, :3] @ np.asarray(v, float)), (lambda p: m[:, :3] @ np.asarray(p, float) + m[:, 3])
    size = lambda key: float(np.linalg.norm(boxes[0][key]))
    one = {key: turn(boxes[0][key]) / size(key) for key in ('width', 'thickness', 'length')}
    middles = [place(box['corner']) + turn(box['width']) / 2 + turn(box['thickness']) / 2 for box in boxes]
    given = {'kind': '"tabs"' if side == 'tab' else '"slots"', 'at': '[' + ', '.join(_point(p) for p in middles) + ']', 'along': _point(middles[0] + 0.01 * one['width']),
             'out': _point(middles[0] + 0.01 * one['length']), 'width': _mm(size('width')), 'thickness': _mm(size('thickness')), 'length': _mm(size('length'))}
    if side == 'tab' and spec.get('corners'):
        given.update(corners=f'"{spec["corners"]}"', cornerSize=_mm(spec['cornerSize']))
    if side == 'slot' and spec.get('slotRelief'):
        given['slotRelief'] = _mm(spec['slotRelief'])
    return given


def _volumes(root, text, wire) -> dict:
    from mtstudio.studio.in_place import owned
    out = {}
    for owner, body in owned(root, text, wire):
        out[owner] = out.get(owner, 0.0) + float(body.get('volume') or 0.0) * MM3
    return out


def write_into_parts(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_mechanism import _matrix
    from mtstudio.kernel.ops.tab_slot import _boxes
    from mtstudio.studio.assembly_levels import _sc
    from mtstudio.studio.in_place import built, file_of, other_uses, owned, pose_of
    from mtstudio.studio.part_levels import _read, _write
    sc, name, path = _sc(), str(params.get('name') or ''), str(params.get('source_path') or '')
    row = sc._row(source, name)
    if row.get('class') != CLASS:
        raise ValueError(f'{name} is not a Tab and slot step')
    parts = {}
    for port in ('tabPart', 'slotPart'):
        text = source[slice(*row['binding_spans'][port])].strip()
        found = re.fullmatch(r'(\w+)\.(\w+)(\[0\])?', text)
        if not found:
            raise ValueError(f'{name} joins {text}, which is not one body of a part: use Tab and slot on the parts themselves')
        parts[port] = found[1]
    files = {}
    for port, part in parts.items():
        try:
            files[port] = file_of(root, source, part)
        except ValueError as error:
            raise ValueError(f'{part} has no part file of its own to write into, so the joint stays in this file. ({error})') from None
    if files['tabPart'][1] == files['slotPart'][1]:
        raise ValueError(f'{parts["tabPart"]} and {parts["slotPart"]} are made from the same file, so each would get both the tabs and the slots. Save one of them as a new part first')
    for port, part in parts.items():
        here, elsewhere = other_uses(root, path, source, part, files[port][0])
        if (here or elsewhere) and params.get('everywhere') not in (True, 'true', 1):
            raise ValueError(f'The file of {part} is also used by {", ".join(here + elsewhere)}, which would change too. Save {part} as a new part first, or say everywhere')

    joint = _joint(built(root, path, source), name)
    spec = _under(joint['tabPart'].get('build') or joint['tabPart'].get('spec'))
    tab, slot = shape_of({'build': spec['tab']}), shape_of({'build': spec['slot']})
    wanted = {parts[port]: float(joint[port]['volume']) * MM3 for port in parts}
    bare = sc.delete_module(root, source, {'name': name, 'bypass': True})[0]
    before = built(root, path, bare)
    stand = {part: pose_of(part, owned(root, bare, before)) for part in parts.values()}

    kept, made = {}, {}
    try:
        for port, side in (('tabPart', 'tab'), ('slotPart', 'slot')):
            part, (_, file) = parts[port], files[port]
            raw, text = _read(file)
            body = [match[1] for match in re.finditer(r'\boutput\s+(?:Solid|List<Solid>)\s+\w+\s+source\s+(?:steps|algorithm)\.(\w+\.\w+)\s*;', text)]
            if len(body) != 1:
                raise ValueError(f'{file.stem} gives {len(body)} bodies, and the joint is written into a part that gives one')
            step = _step(_boxes({**spec, 'side': side}, tab, slot), spec, side, stand[part].Inverted())
            changed, _, done = sc.insert_module(root, text, {'class': WRITES, 'name': 'tabs' if side == 'tab' else 'slots', 'separate': True, 'bindings': {'solid': body[0], **step}})
            made[part] = done.get('name') or ('tabs' if side == 'tab' else 'slots')
            kept[file] = raw
            _write(file, changed, raw)
        after = built(root, path, bare)
        bodies, volumes = owned(root, bare, after), _volumes(root, bare, after)
        for part in parts.values():
            here = [value for row in _matrix(pose_of(part, bodies)) for value in row]
            there = [value for row in _matrix(stand[part]) for value in row]
            if max(abs(a - b) for a, b in zip(here, there)) > 1e-7:
                raise ValueError(f'{part} would stand somewhere else: it is mated by a face the joint changes. Mate it by another face')
            if abs(volumes[part] - wanted[part]) > 0.01 + 1e-6 * wanted[part]:
                raise ValueError(f'{part} would come out as {volumes[part]:.1f} mm3 and not the {wanted[part]:.1f} mm3 it has here')
    except Exception as error:
        for file, raw in kept.items():
            file.write_bytes(raw)
        if isinstance(error, ValueError):
            raise ValueError(f'The part files are as they were. {error}') from None
        raise
    said = ' and '.join(f'{files[port][1].name} ({"tabs" if port == "tabPart" else "slots"})' for port in parts)
    return bare, f'{name} is now in the part files: {said}. Save this assembly too; Undo here does not change the part files back', {'changed_files': [file.relative_to(root).as_posix() for file in kept], 'steps': made}


READ_COMMANDS: dict = {}
EDIT_COMMANDS = {'component.tab_slot': ("Write a Tab and slot of this assembly into the two part files. The files are changed and saved; the step here goes", 'name: the Tab and slot step; everywhere?: also when others use the files',
                                        write_into_parts)}
