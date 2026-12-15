"""The lines of a cut list: members and plates, each with its item number (audit TR-024, TR-025, TR-026 and TR-028, 2026-12-13).

The list left out what a plate is cut from, its lines were numbered for the file alone, and a welder could not find a line in the view. Now the number of a
line is the number its bodies have in the parts list, so the cut list, the parts list and the balloons of a drawing say the same. A line whose bodies stand on
two lines of the parts list (equal bars made by two features) shows both numbers.
"""
from __future__ import annotations

# what a member, a plate or a tube writes about itself for the lists: anything else a person gave the part is a column of its own
OWN_WORDS = {'Stock', 'Wall', 'Cut length', 'End cuts', 'Stock length', 'Kerf', 'Plate', 'Path', 'Holes', 'End cap', 'Base plate', 'Tube bends', 'Tube end', 'Bends', 'Standard', 'Run',
             'Wire', 'Wires', 'Cable length', 'Tightest radius', 'Branch table', 'Piece', 'Stock size', 'Preparation', 'Component', 'Shape', 'Thread', 'Wire diameter'}
FIRST = ('Part number', 'Name', 'Description', 'Finish', 'Supplier', 'Remark')


def item_numbers(meshes):
    """index of a body -> its number in the parts list (the number its balloon shows)."""
    from mtstudio.kernel.geometry_export import bom_groups
    kept = [index for index, mesh in enumerate(meshes) if not (isinstance(mesh.get('sheet'), dict) and mesh['sheet'].get('flat'))]
    return {kept[index]: number for number, (_, row) in enumerate(bom_groups([meshes[index] for index in kept]), 1) for index in row['parts']}


def item_text(parts, numbers):
    """The item numbers of the bodies `parts` as one text: 3, or 3 + 5 when they stand on two lines of the parts list."""
    return ' + '.join(str(number) for number in sorted({numbers[index] for index in parts if index in numbers}))


def plate_sizes(properties):
    """(length, width, thickness) in mm of a plate, or None for a member."""
    parts = str(properties.get('Plate') or '').removesuffix(' mm').split(' x ')
    try:
        return tuple(float(part) for part in parts) if len(parts) == 3 else None
    except ValueError:
        return None


def cut_lines(meshes, by_component=False):
    """[{component, stock, length, ends, material, plate, parts, quantity, mass, known, item}] in the order of the list: members first, then plates."""
    from mtstudio.kernel.geometry_frame import plain_ends
    from mtstudio.kernel.same_shape import group_same
    component = {}
    if by_component:
        from mtstudio.kernel.mesh_origin import top_instances
        for row in top_instances(meshes):
            name = row['file'].rsplit('/', 1)[-1] or row['name']      # two copies of one sub-assembly are one group
            component.update({index: name for index in row['members']})
    alike = {}
    for index, mesh in enumerate(meshes):
        properties = mesh.get('properties') or {}
        if 'Stock' not in properties or 'Weld size' in properties:
            continue
        key = (component.get(index, ''), bool(plate_sizes(properties)), properties['Stock'], properties.get('Cut length', ''), properties.get('Plate', ''), plain_ends(properties.get('End cuts')),
               mesh.get('material', ''))
        alike.setdefault(key, []).append((index, mesh))
    if not alike:
        return []
    numbers, out = item_numbers(meshes), []
    for (group, _, stock, length, _, ends, material), items in sorted(alike.items()):      # bars that read the same are one line only when they are the same part
        for number, (how, same) in enumerate(group_same(items)):
            weighed = [meshes[index]['volume'] * meshes[index]['density'] for index in same if meshes[index].get('density') and meshes[index].get('volume')]
            plate = plate_sizes(meshes[same[0]].get('properties') or {})
            out.append({'component': group, 'stock': stock, 'length': f'{plate[0]:g} mm' if plate else length, 'ends': f"{ends} ({how}{'' if number < 2 else f' {number}'})" if how else ends, 'material': material,
                        'plate': plate, 'parts': same, 'quantity': len(same), 'mass': sum(weighed), 'known': len(weighed),
                        'item': item_text(same, numbers) or '-'})
    return out


def extra_columns(meshes, lines):
    """The properties people gave the listed parts (a finish, a supplier, a remark), the usual ones first: each is a column."""
    found = {key for line in lines for index in line['parts'] for key, value in (meshes[index].get('properties') or {}).items() if str(value).strip()} - OWN_WORDS
    return [key for key in FIRST if key in found] + sorted(found - set(FIRST))


def said(meshes, line, key):
    return '; '.join(dict.fromkeys(str(value) for value in ((meshes[index].get('properties') or {}).get(key) for index in line['parts']) if value not in (None, '')))


def cut_list(meshes, by_component=False):
    """CSV: members and plates grouped by stock, size, end cuts and material, with quantities, mass and totals per stock.
    Mass is the modelled solid's exact volume times its material's density (mitres and trimmed ends included), so it can
    differ a little from a supplier's kg/m table; a member with no material has no mass."""
    import csv
    import io
    lines = cut_lines(meshes, by_component)
    if not lines:
        raise ValueError('The model has no frame members: add some with Weldments > Structural member')
    plates, extra = any(line['plate'] for line in lines), extra_columns(meshes, lines)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['item', 'stock', 'cut_length_mm', 'end_cuts_deg', 'material', 'quantity', 'total_length_mm', 'unit_mass_kg', 'total_mass_kg',
                     *(['width_mm', 'thickness_mm'] if plates else []), *(['component'] if by_component else []), *(key.lower().replace(' ', '_') for key in extra)])
    totals, grand_length, grand_mass, unmassed = {}, 0.0, 0.0, 0
    for line in lines:
        quantity, value, plate = line['quantity'], float(line['length'].split()[0]) if line['length'] else 0.0, line['plate']
        whole = line['known'] == quantity
        unmassed += quantity - line['known']
        grand_length += 0.0 if plate else value * quantity
        grand_mass += line['mass']
        total = totals.setdefault((bool(plate), line['stock'], line['material']), [0.0, 0.0])
        total[0] += value * quantity
        total[1] += line['mass']
        writer.writerow([line['item'], line['stock'], f'{value:g}', line['ends'], line['material'], quantity, '' if plate else f'{value * quantity:g}',
                         f"{line['mass'] / quantity:.4g}" if whole else '', f"{line['mass']:.4g}" if whole else '',
                         *(([f'{plate[1]:g}', f'{plate[2]:g}'] if plate else ['', '']) if plates else []), *([line['component']] if by_component else []), *(said(meshes, line, key) for key in extra)])
    for (plate, stock, material), (length, mass) in sorted(totals.items()):      # a plate has no running length to buy
        writer.writerow(['TOTAL', stock, '', '', material, '', '' if plate else f'{length:g}', '', f'{mass:.4g}' if mass else ''])
    if len(totals) > 1:
        writer.writerow(['TOTAL', 'all stock', '', '', '', '', f'{grand_length:g}', '', f'{grand_mass:.4g}' if grand_mass else ''])
    if unmassed:
        writer.writerow([f'# {unmassed} member(s) have no material: assign one for their mass'])
    writer.writerow(['# The item is the number of the part in the parts list and in its balloon'])
    writer.writerow(['# Mass is the modelled solid volume x material density; a supplier kg/m table differs a little (corner radii and mitres)'])
    return out.getvalue().encode('utf-8')
