"""Production > Build, step 3 (2026-12-24): what to buy for the batch. The stock sizes that could be used are compared, and the best is on the list.

The parts and their processes are the product table's (geometry_build); the sheets are nested by geometry_nest and the bars cut by geometry_frame, so
there is one nest and one cut plan. The sizes to compare are in Specs/stock.json (`sizes_mm` of a sheet, `bars_mm` of a bar) and the shop profile.
Best is the least material bought for the whole batch (area of sheet, length of bar), then the fewest pieces, then the order of the list. One size is used
for each material and thickness: sizes are not mixed. What cannot be planned is said, never guessed.
"""
from __future__ import annotations

import csv
import io
import math
import re

COLUMNS = ['kind', 'what', 'size', 'count', 'for', 'used_percent', 'compared', 'note']
FREE_UP_TO = 60      # more pieces than this in one thickness and material are nested by their rectangles: turning each outline would take minutes


# ---------------------------------------------------------------- outlines of flat parts that were not drawn with Sheet Metal
def _loops(shape):
    """The outline and holes (mm) of the largest flat face, with its longest straight edge along x."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge, occ_wire
    from mtstudio.kernel.part_recognition import _dot, _faces
    _, _, way, _, face = max((row for row in _faces(shape) if row[1] == 'plane'), key=lambda row: row[0])
    side = min(((1, 0, 0), (0, 1, 0), (0, 0, 1)), key=lambda axis: abs(_dot(axis, way)))
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    across = cross(way, side)
    size = math.sqrt(_dot(across, across))
    across = tuple(value / size for value in across)
    along = cross(across, way)
    loops, straight, wires = [], (0.0, 0.0), TopExp_Explorer(face, TopAbs_WIRE)
    while wires.More():
        points, walk = [], BRepTools_WireExplorer(occ_wire(wires.Current()))
        while walk.More():
            edge = occ_edge(walk.Current())
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            if edge.Orientation() == TopAbs_REVERSED:
                first, last = last, first
            steps = 1 if curve.GetType() == GeomAbs_Line else 48
            run = []
            for k in range(steps + 1):
                at = curve.Value(first + (last - first) * k / steps)
                xyz = (at.X() * 1000, at.Y() * 1000, at.Z() * 1000)
                run.append((_dot(xyz, along), _dot(xyz, across)))
            if steps == 1 and math.dist(*run) > straight[0]:
                straight = (math.dist(*run), math.atan2(run[1][1] - run[0][1], run[1][0] - run[0][0]))
            points += run[:-1]
            walk.Next()
        loops.append(points)
        wires.Next()
    c, s = math.cos(-straight[1]), math.sin(-straight[1])
    return [[(x * c - y * s, x * s + y * c) for x, y in loop] for loop in loops]


def _flat_part(row, shop_sheet):
    """The row's part as geometry_nest wants it, or None when it has no flat outline."""
    from mtstudio.kernel import geometry_nest as nesting
    from mtstudio.kernel.geometry_kernel import shape_of
    mesh, form = row['bodies'][0], row['found'].form
    if isinstance(mesh.get('sheet'), dict) or nesting._stock_of(mesh):
        try:
            return {**nesting._parts_to_nest([mesh], shop_sheet)[0], 'label': row['part']}
        except (ValueError, KeyError, TypeError):
            return None
    if not form or form['kind'] != 'flat':
        return None
    try:
        loops = _loops(shape_of(mesh))
    except (ValueError, KeyError, TypeError, RuntimeError):
        loops = []
    solid = (mesh.get('volume') or 0.0) * 1e9 / form['thickness']
    if not loops or abs(nesting.net_area(loops, 0.0) - solid) > 0.05 * solid:      # its face is in pieces: the rectangle it is cut from
        length, width = form['length'], form['width']
        loops = [[(0.0, 0.0), (length, 0.0), (length, width), (0.0, width)]]
    xs, ys = [p[0] for loop in loops for p in loop], [p[1] for loop in loops for p in loop]
    return {'label': row['part'], 'drawn': [('line', a, b) for loop in loops for a, b in zip(loop, loop[1:] + loop[:1])], 'origin': (min(xs), min(ys)),
            'width': max(xs) - min(xs), 'height': max(ys) - min(ys), 'loops': loops, 'area': nesting.net_area(loops, 0.0), **nesting._own(mesh),
            'stock': (round(form['thickness'], 4), str(mesh.get('material') or ''), nesting._sheet_size(mesh, shop_sheet))}


# ---------------------------------------------------------------- sheets
def sheet_plans(rows, shop, library=None):
    """(plans, left): for each thickness and material of sheet {'thickness', 'material', 'family', 'names', 'options', 'sheets', 'note'}, its best size first in
    `options` ({'size', 'count', 'area', 'used'}) and nested in `sheets`; `left` is [(row, why)] of the parts that no sheet is planned for."""
    from mtstudio.kernel import geometry_nest as nesting
    library = nesting.stock_library() if library is None else library
    shop_sheet = tuple(float(value) for value in (shop.get('sheet_mm') or nesting.DEFAULT_SHEET)[:2])
    groups, left = {}, []
    for row in rows:
        if row['found'].process not in ('sheet', 'board'):
            continue
        part = _flat_part(row, shop_sheet)
        if part is None:
            bent = (row['found'].form or {}).get('kind') == 'bent'
            left.append((row, 'bent, and drawn as a solid: its blank is not known. Draw it with Sheet Metal to plan its sheet' if bent else 'no flat outline: its sheet is not planned'))
            continue
        thickness, material, size = part['stock']
        family = nesting._family(material, thickness, library)
        if family is None and row['found'].process == 'board' and not part['own_size']:
            left.append((row, f'no sheet sizes are listed for {material or "it"}, {thickness:g} mm'))
            continue
        key = (thickness, material, size if part['own_size'] else None)
        groups.setdefault(key, {'family': family, 'parts': []})['parts'].append((row, part))
    plans = []
    for (thickness, material, own), group in sorted(groups.items(), key=lambda item: (item[0][1], item[0][0])):
        name, entry = group['family'] or ('', {})
        sizes = [own] if own else [tuple(float(value) for value in size[:2]) for size in entry.get('sizes_mm') or []] or [shop_sheet]
        note = 'the size its Sheet size property names' if own else '' if name else f'{thickness:g} mm {material} is not in the stock list: the shop\'s own sheet is used'
        grain = bool(entry.get('grain'))
        held = []
        for row, part in group['parts']:
            part = {**part, 'grain': part.get('grain', grain)}
            if any(_goes_on(part, size) for size in sizes):
                held.append((row, part))
            else:
                left.append((row, f'{part["width"]:.0f} x {part["height"]:.0f} mm is larger than every listed sheet of it'))
        if not held:
            continue
        options = []
        for size in sizes:
            if not all(_goes_on(part, size) for _, part in held):
                continue
            pieces = [{**part, 'stock': (thickness, material, size), 'label': f"{part['label']} #{k + 1}" if row['batch'] > 1 else part['label']}
                      for row, part in held for k in range(row['batch'])]
            free = len(pieces) <= FREE_UP_TO and all(piece['loops'] for piece in pieces)
            try:
                sheets = nesting.nest_free(pieces) if free else nesting.nest_rect(pieces)
            except ValueError:
                continue
            new = [sheet for sheet in sheets if not sheet.get('remnant')]
            area = len(new) * size[0] * size[1]
            options.append({'size': size, 'count': len(new), 'area': area, 'used': 100 * sum(sheet['used'] for sheet in new) / area if area else 0.0, 'sheets': sheets})
        if not options:
            left += [(row, 'the parts of this thickness do not all fit on one listed size') for row, _ in held]
            continue
        options.sort(key=lambda option: (option['area'], option['count']))      # a stable sort: the list's own order decides between equals
        kept = [sheet['remnant'] for sheet in options[0]['sheets'] if sheet.get('remnant')]
        note = '; '.join(filter(None, [note, f'and remnant {", ".join(kept)} from the stock list' if kept else '']))
        plans.append({'thickness': thickness, 'material': material, 'family': name, 'names': _names(row for row, _ in held), 'options': options,
                      'sheets': options[0]['sheets'], 'note': note, 'rough': sum(row['batch'] for row, _ in held) > FREE_UP_TO})
    return plans, left


def _goes_on(part, size):
    from mtstudio.kernel.geometry_nest import GAP, _grain_angles
    fits = lambda w, h: w + 2 * GAP <= size[0] and h + 2 * GAP <= size[1]
    turns = _grain_angles(part, size, (0.0, 90.0))
    return 0.0 in turns and fits(part['width'], part['height']) or 90.0 in turns and fits(part['height'], part['width'])


# ---------------------------------------------------------------- bars
def _bar_lengths(material, shop, library):
    """The lengths (mm) a material's bars are bought in: `bars_mm` of the first family of the stock list that matches it, else the shop's."""
    for entry in library.values():
        if isinstance(entry, dict) and entry.get('match') and entry.get('bars_mm') and re.search(entry['match'], str(material or ''), re.IGNORECASE):
            return [float(value) for value in entry['bars_mm']]
    return [float(shop.get('bar_mm') or 6000)]


def bar_plans(rows, shop, library=None):
    """(plans, left) as sheet_plans gives them, for the parts sawn from bar: {'section', 'material', 'names', 'options': [{'size', 'count', 'area', 'used', 'bars'}], 'note'}.
    A member that names its own stock length (other than the usual 6 m) is cut from that."""
    from mtstudio.kernel.geometry_cost import length_mm
    from mtstudio.kernel.geometry_frame import bar_plan
    from mtstudio.kernel.geometry_nest import stock_library
    library = stock_library() if library is None else library
    groups, left = {}, []
    for row in rows:
        if row['found'].process != 'frame':
            continue
        mesh, form = row['bodies'][0], row['found'].form
        properties = mesh.get('properties') or {}
        kerf, own = float(shop.get('saw_kerf_mm') or 0), None
        if properties.get('Cut length') and properties.get('Stock'):
            section, cut = str(properties['Stock']), length_mm(properties['Cut length'])
            kerf = length_mm(properties.get('Kerf')) if properties.get('Kerf') else kerf
            own = length_mm(properties.get('Stock length'))
            own = own if own and abs(own - 6000) > 1e-6 else None
        elif form and form['kind'] == 'bar':
            section, cut = row['stock'].split(',')[0], form['length']
        else:
            left.append((row, 'not one section along its length: its bar is not planned'))
            continue
        groups.setdefault((section, str(mesh.get('material') or ''), kerf, own), []).append((row, round(cut, 1)))
    plans = []
    for (section, material, kerf, own), members in sorted(groups.items(), key=lambda item: item[0][:3]):
        lengths = [own] if own else _bar_lengths(material, shop, library)
        held = [(row, cut) for row, cut in members if cut + kerf <= max(lengths)]
        left += [(row, f'{cut:g} mm is longer than every listed bar of it') for row, cut in members if cut + kerf > max(lengths)]
        if not held:
            continue
        options = []
        for length in lengths:
            if any(cut + kerf > length for _, cut in held):
                continue
            cuts = [{'properties': {'Stock': 'bar', 'Cut length': f'{cut:g} mm', 'Stock length': f'{length:g} mm', 'Kerf': f'{kerf:g} mm'}} for row, cut in held for _ in range(row['batch'])]
            (count, used, bars), = bar_plan(cuts).values()
            options.append({'size': length, 'count': count, 'area': count * length, 'used': 100 * used / (count * length), 'bars': bars})
        options.sort(key=lambda option: (option['area'], option['count']))
        plans.append({'section': section, 'material': material, 'names': _names([row for row, _ in held], [cut for _, cut in held]), 'options': options,
                      'note': 'the length its Stock length names' if own else ''})
    return plans, left


def _names(rows, lengths=None):
    """'4 x Leg, 2 x Rail'; with lengths '4 x Leg 717 mm', and only the length of a member that is named after its own section."""
    counts = {}
    for k, row in enumerate(rows):
        name = row['part'] if lengths is None else f"{'' if row['stock'].startswith(row['part']) else row['part'] + ' '}{lengths[k]:g} mm"
        counts[name] = counts.get(name, 0) + row['batch']
    return ', '.join(f'{count} x {name}' for name, count in counts.items())


# ---------------------------------------------------------------- the list
def _compared(options, size_words, one):
    """'1250 x 2500 mm: 2 sheets, 41% used | ...', the best first; '' when there was nothing to compare."""
    if len(options) < 2:
        return ''
    return ' | '.join(f"{size_words(option['size'])}: {option['count']} {one}{'' if option['count'] == 1 else 's'}, {option['used']:.0f}% used" for option in options)


def buy_rows(meshes, density=None, query=None, root=None, library=None):
    """(rows as dicts in COLUMNS, notes)."""
    from mtstudio.kernel.geometry_build import build_rows
    from mtstudio.kernel.geometry_nest import stock_library
    library = stock_library() if library is None else library
    parts, shop, _ = build_rows(meshes, density, query, root)
    out, notes = [], [f'For {shop["quantity"]} product(s), shop {shop["name"]}.']
    add = lambda kind, what, size, count, names, option=None, compared='', note='': out.append(
        {'kind': kind, 'what': what, 'size': size, 'count': count, 'for': names, 'used_percent': f"{option['used']:.0f}" if option else '', 'compared': compared, 'note': note})
    sheets, left = sheet_plans(parts, shop, library)
    sheet_size = lambda size: f'{size[0]:g} x {size[1]:g} mm'
    for plan in sheets:
        best = plan['options'][0]
        rough = 'nested by rectangles, so it may take fewer' if plan['rough'] else ''
        spare = 'hardly used: ask for an offcut or a piece cut to size' if best['count'] == 1 and best['used'] < 20 else ''
        add('sheet', f"{plan['material']} sheet, {plan['thickness']:g} mm", sheet_size(best['size']), best['count'], plan['names'], best if best['count'] else None,
            _compared(plan['options'], sheet_size, 'sheet'), '; '.join(filter(None, [plan['note'], rough, spare])))
    bars, loose = bar_plans(parts, shop, library)
    for plan in bars:
        best = plan['options'][0]
        section = re.sub(r'\s+bar$', '', plan['section'])
        add('bar', f"{plan['material']} bar, {section}".strip(), f"{best['size']:g} mm", best['count'], plan['names'], best, _compared(plan['options'], lambda size: f'{size:g} mm', 'bar'), plan['note'])
    for row, why in left + loose:
        add('cut to size', f"{row['material'] or 'No material'}: {row['stock'] or row['part']}", '', row['batch'], _names([row]), note=why)
    for row in parts:      # a plate joined to the end of a member is one solid with it, but it is cut from its own material
        for word in ('Base plate', 'End cap'):
            said = (row['bodies'][0].get('properties') or {}).get(word)
            if said and row['found'].process == 'frame':
                add('cut to size', f"{row['material']} {word.lower()}, {said}".strip(), '', row['batch'], _names([row]), note='part of the member: its size is not planned on a sheet')
    grams = {}
    for row in parts:
        process = row['found'].process
        if process == 'machined':
            add('block', f"{row['material']} block", row['stock'], row['batch'], _names([row]), note='the finished size: add what the machining takes off')
        elif process in ('printed', 'moulded'):
            grams.setdefault((process, row['material']), []).append(row)
    for (process, material), rows in grams.items():
        volume = sum((row['bodies'][0].get('volume') or 0.0) * row['batch'] for row in rows)
        add('material', f'{material} for {"3D printing" if process == "printed" else "moulding"}', f'{volume * 1e6:.4g} cm3', '', _names(rows),
            note='the parts only, no supports or waste' if process == 'printed' else 'the parts only, no runners')
    for row in parts:
        if row['found'].process == 'bought':
            add('part', row['part'], '', row['batch'], '', note=row['description'])
    open_rows = [row['part'] for row in parts if row['found'].process in ('unclear', 'other')]
    if open_rows:
        notes.append(f'{len(open_rows)} part(s) are not on this list, because how they are made is not chosen or has no stock yet: {", ".join(open_rows[:8])}{" and more" if len(open_rows) > 8 else ""}.')
    if sheets or bars:
        notes.append('The best size buys the least material for the batch, then the fewest pieces. Sizes are not mixed. Add the sizes you can buy to User Library/Specs/stock.json.')
    if any('Weld size' in (mesh.get('properties') or {}) for mesh in meshes):
        notes.append('Welding wire is not on this list.')
    return out, notes


def buy_csv(meshes, density=None, query=None, root=None):
    rows, notes = buy_rows(meshes, density, query, root)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows([[row[column] for column in COLUMNS] for row in rows])
    for note in notes:
        writer.writerow([f'# {note}'])
    return out.getvalue().encode('utf-8')


def best_nest_svg(meshes, density=None, query=None, root=None):
    """The nest layout on the sheet sizes of the shopping list."""
    from mtstudio.kernel.geometry_build import build_rows
    from mtstudio.kernel.geometry_nest import sheets_svg
    parts, shop, _ = build_rows(meshes, density, query, root)
    plans, _ = sheet_plans(parts, shop)
    if not plans:
        raise ValueError('No part of this model is planned on a sheet: see the shopping list for why.')
    return sheets_svg([sheet for plan in plans for sheet in plan['sheets']])
