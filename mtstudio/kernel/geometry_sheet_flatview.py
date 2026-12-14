"""Sheet > Flat view (design tools audit SM-012, 2026-12-08: the flat pattern could be shown in place of the part or exported, never beside it):
each sheet-metal part's flat pattern as a drawing, with its bend list, for the flat-view panel next to the 3D view (ui/src/SheetFlatPanel.jsx).

For each part: the outline of the flat pattern in its base plane, in millimetres (what the flat DXF draws: lines, arcs, circles), and one row per
bend in the order of the bend table (number, direction up or down, angle, inside radius, the bend line's length, the flange's length). Each bend
also carries where its bend line lies: `flat` on the drawing (mm), `folded` on the part as built and `laid` on the part laid flat (Sheet > Flatten),
both in model metres, so a pick in either view can find the bend and both views can show it; `reach` is how far from that line a click on the
folded part still names the bend.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_sheet import _add, _bend_points, _direction, _flat_drawing, _mul, bend_allowance, flat_layout


def _r(values, digits=4):
    return [round(float(value), digits) for value in values]


def _ends(bend):
    """Where the bend line starts and ends along the bend: a closed corner's bend line stops at the corner, not at the end of the lengthened bend."""
    ends = [0.0, bend['width']]
    for corner in bend.get('corners', []):
        ends[0 if corner['side'] < 0 else 1] = corner['at']
    return ends


def _folded_line(bend, ends):
    """The bend line on the folded part: along the middle of the bend, half way round it and half way through the sheet (model metres)."""
    centre, _, _, _ = _bend_points(bend)
    half, middle = bend['angle'] / 2, bend['radius'] + bend['thickness'] / 2
    at = _add(centre, _mul(middle, _add(_mul(math.sin(half), bend['o']), _mul(-math.cos(half), bend['n']))))
    return [_r(_add(at, _mul(end, bend['d'])), 7) for end in ends]


def part_view(mesh):
    """One sheet-metal part as the flat view shows it: {'outline', 'bends', 'size'} (see the module text)."""
    sheet = mesh['sheet']
    drawn = _flat_drawing(mesh)
    outline, lines = [], []
    for item in drawn:
        if item[0] == 'line':
            outline.append({'kind': 'line', 'a': _r(item[1]), 'b': _r(item[2])})
        elif item[0] == 'circle':
            outline.append({'kind': 'circle', 'centre': _r(item[1]), 'radius': round(item[2], 4)})
        elif item[0] == 'arc':
            outline.append({'kind': 'arc', 'centre': _r(item[1]), 'radius': round(item[2], 4), 'from': round(item[3], 4), 'to': round(item[4], 4)})
        elif item[0] == 'bend':
            lines.append(item)
    bends = []
    for number, (item, line) in enumerate(zip(flat_layout(sheet), lines), 1):
        bend, ends = item['bend'], _ends(item['bend'])
        centre = _add(item['flat']['start'], _mul(bend_allowance(bend) / 2, item['flat']['o']))
        bends.append({'number': number, 'direction': _direction(item, sheet['normal']), 'angle': round(math.degrees(bend['angle']), 4),
                      'radius': round(bend['radius'] * 1000, 4), 'length': round((ends[1] - ends[0]) * 1000, 4), 'flange': round(bend['length'] * 1000, 4),
                      'on': 'base' if bend['parent'] < 0 else f"bend {bend['parent'] + 1}",
                      'flat': [_r(line[1]), _r(line[2])], 'folded': _folded_line(bend, ends),
                      'laid': [_r(_add(centre, _mul(end, item['flat']['d'])), 7) for end in ends], 'reach': round(2 * (bend['radius'] + bend['thickness']), 7)})
    points = [p for item in outline for p in ((item['a'], item['b']) if item['kind'] == 'line' else
              ((item['centre'][0] - item['radius'], item['centre'][1] - item['radius']), (item['centre'][0] + item['radius'], item['centre'][1] + item['radius'])))]
    size = [min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)] if points else [0, 0, 0, 0]
    return {'outline': outline, 'bends': bends, 'box': _r(size)}


def flat_view(meshes):
    """The flat view of every sheet-metal part of a model (the folded parts; a model of flat patterns only shows those). A part whose flat pattern
    cannot be made is listed with the reason, so the panel can say so."""
    sheets = [mesh for mesh in meshes if isinstance(mesh.get('sheet'), dict)]
    chosen = [mesh for mesh in sheets if not mesh['sheet'].get('flat')] or sheets
    parts = []
    for index, mesh in enumerate(chosen):
        label = str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')
        row = {'id': mesh.get('id'), 'label': label, 'flat': bool(mesh['sheet'].get('flat'))}
        try:
            row.update(part_view(mesh))
        except (ValueError, RuntimeError, KeyError) as error:
            row.update({'outline': [], 'bends': [], 'box': [0, 0, 0, 0], 'error': str(error)})
        parts.append(row)
    return {'title': 'Flat view', 'parts': parts,
            'summary': [['Sheet-metal parts', len(parts), ''], ['Bends', sum(len(part['bends']) for part in parts), '']]}
