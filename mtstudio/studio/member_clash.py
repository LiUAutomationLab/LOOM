"""Right after a frame member is made or changed: does it run into a body it was not told to stop at (audit TR-008, 2026-12-13)? A member stops by itself only
at the other lines of its own feature; a cross bar between two rails made earlier ran into both and nothing was said. Asked beside the build, like the
check after a mate (near_clash.py), so nothing waits for it."""
from __future__ import annotations

import re
import time

from mtstudio.language.mt_source_document import mask, sections

SECONDS = 4.0
FLOOR = 1e-9      # m3: one cubic millimetre, below it is rounding at a shared face
MEMBER = re.compile(r'Geometry\.Weldments\.(?:StructuralMember|CustomStructuralMember|FrameMember|CustomFrameMember|BentTube|TrimExtendMember)$')


def shown_as(source, module):
    """The names of the outputs that show what `module` makes, straight or through a line that puts it in a list."""
    masked = mask(source)
    signature = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if signature is None:
        return set()
    lists = {found.group(1) for found in re.finditer(r'\blet\s+[\w<>]+\s+(\w+)\s*=([^;]*);', masked) if re.search(rf'\b{re.escape(module)}\.', found.group(2))}
    lists |= {found.group(2) for found in re.finditer(r'\bappend\s+(\w+)\.[^;]*?\bto\s+(\w+)\s*;', masked) if found.group(1) == module}
    rows = re.finditer(r'output\s+[\w<>]+\s+(\w+)\s+source\s+(?:steps|algorithm)\.(\w+)', masked[signature['open']:signature['end']])
    return {row.group(1) for row in rows if row.group(2) == module or row.group(2) in lists}


def member_clash(source, module, bodies):
    """Rows {a, b, overlap_m3, at_m} for the bodies of `module` and what they run into, or None when it is no frame member."""
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap
    from mtstudio.kernel.interference import body_info, clash
    from mtstudio.studio.studio_commands import list_modules
    row = next((item for item in list_modules(source or '') if item['name'] == module), None)
    if row is None or not MEMBER.search(row['class']):
        return None
    mine = shown_as(source, module)
    names = [re.split(r'[\[ ]', str(mesh.get('output_port') or label).strip())[0] for _, label, mesh, _ in bodies]
    boxes, shapes = [_box_of(shape) for _, _, _, shape in bodies], {k: shape for k, (_, _, _, shape) in enumerate(bodies)}
    info = {k: {**body_info({**mesh, 'id': str(k)}), 'part': ''} for k, (_, _, mesh, _) in enumerate(bodies)}
    started, rows, cut = time.monotonic(), [], False
    welds = lambda k: 'Weld size' in (bodies[k][2].get('properties') or {})      # a bead lies against the members it joins
    for a in (k for k, name in enumerate(names) if name in mine):
        for b, name in enumerate(names):
            if b == a or name in mine or bodies[b][2].get('reference_only') or welds(b) or not _boxes_overlap(boxes[a], boxes[b], 0.0):
                continue
            if time.monotonic() - started > SECONDS:
                cut = True
                break
            hit = clash(info, shapes, a, b)
            if hit and not hit['expected'] and hit['volume'] * 1e-9 > FLOOR:
                rows.append({'a': str(bodies[a][1]), 'b': str(bodies[b][1]), 'overlap_m3': hit['volume'] * 1e-9, 'at_m': [value / 1000 for value in hit['at']]})
    return {'rows': sorted(rows, key=lambda item: -item['overlap_m3']), 'truncated': cut, 'say': 'Add it to Fit between of the member, so its ends stop there.' if rows else ''}
