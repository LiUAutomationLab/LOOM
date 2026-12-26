"""The Build table of a product (Production > Build; export `build`): one row for each different part, with how many, made or bought, its material, its
process, what it is cut from, and whether that was stated in the MT code, guessed from the shape, or is still to choose.

It joins what Production already works out: the lines are the bill of materials', the same part on several of them put on one row with their item numbers,
and the pieces of a welded unit each on a row of their own; the process is the one the route, the cost and the footprint use (part_recognition), and `see` names the outputs that go into detail. It reads the model and changes nothing.
"""
from __future__ import annotations

import csv
import io
import math

from mtstudio.kernel.part_recognition import STATED, Recognised

COLUMNS = ['item', 'part', 'description', 'quantity', 'batch', 'make_or_buy', 'material', 'process', 'stock', 'known', 'why', 'choices', 'see']


def _see(mesh, found):
    """The outputs that show more of this part: export formats, the first the most useful."""
    properties = mesh.get('properties') or {}
    if found.process == 'bought':
        return ['bom']
    if isinstance(mesh.get('sheet'), dict):
        return ['nest', 'sheetlist', 'route']
    if 'Stock' in properties and properties.get('Cut length'):
        return ['cutlist', 'cutplan', 'route']
    if found.process == 'machined':
        return ['route', 'camgcode']
    return ['route']


def _placed(meshes, indices, roles):
    """How many of one part file these bodies are: a bought castor of seven bodies is one. Each time the file is put in, its bodies are counted; a body
    that comes back is a copy, made by a pattern or by placing the same part again."""
    from collections import Counter
    from mtstudio.kernel.mesh_origin import chain_of, part_link
    put_in = {}
    for index in indices:
        chain, link = chain_of(meshes[index]), part_link(meshes[index], roles)
        body = (chain[0].get('instance_path') if chain else index, f"{meshes[index].get('volume', 0.0):.9f}")
        put_in.setdefault(str((link or {}).get('instance_path') or ''), Counter())[body] += 1
    return sum(math.gcd(*bodies.values()) for bodies in put_in.values())


def _entries(meshes, density, root):
    """The lines of the bill of materials as parts to make or buy: [{'item', 'key', 'indices', 'count', 'whole', 'name', 'description', 'of'}]. A unit that is
    welded together or marked One line in parts list gives a line for each of its pieces (1.1, 1.2), unless the whole unit is bought."""
    from mtstudio.kernel.geometry_export import bom_groups, part_columns
    from mtstudio.kernel.one_line_items import ONE_LINE
    from mtstudio.kernel.part_recognition import in_bought_folder

    def same(mesh):      # which component a part stands in does not make it another part
        properties = {name: value for name, value in (mesh.get('properties') or {}).items() if name != 'Component'}
        return part_columns({**mesh, 'properties': properties})

    out = []
    for number, (key, row) in enumerate(bom_groups(meshes, density), 1):
        first = meshes[row['parts'][0]]
        unit = first.get(ONE_LINE) if key[1] == 'component' else None
        if unit and (in_bought_folder(unit.get('file')) or all(in_bought_folder(meshes[index].get('part_file')) for index in row['parts'])):
            out.append({'item': str(number), 'key': ('unit', unit.get('file') or key), 'indices': row['parts'], 'count': row['quantity'], 'whole': True,
                        'name': key[5][0] or key[0], 'description': key[0], 'of': ''})
        elif unit:
            pieces = {}
            for index in row['parts']:
                mesh = meshes[index]
                form = (mesh['part_file'], mesh.get('part_config', '')) if mesh.get('part_file') else (f"{mesh.get('volume', 0.0):.9f}",)
                pieces.setdefault((form, mesh.get('material', ''), same(mesh)), []).append(index)
            for place, (piece, indices) in enumerate(pieces.items(), 1):
                columns = piece[2]
                name = columns[0] or columns[1] or str(meshes[indices[0]].get('part_file') or '').rsplit('.', 1)[-1] or str(meshes[indices[0]].get('label') or key[0])
                out.append({'item': f'{number}.{place}', 'key': ('piece', key[0], *piece), 'indices': indices, 'count': len(indices), 'whole': False,
                            'name': name, 'description': columns[1], 'of': key[0]})
        elif in_bought_folder(first.get('part_file')):
            out.append({'item': str(number), 'key': ('bought', first['part_file']), 'indices': row['parts'], 'count': None, 'whole': False,
                        'name': key[5][0] or key[0], 'description': key[0], 'of': ''})
        else:
            out.append({'item': str(number), 'key': (*key[:5], same(first) if len(key) > 5 and key[1] != 'harness' else (), *key[6:]), 'indices': row['parts'],
                        'count': row['quantity'], 'whole': False, 'name': key[5][0] or key[5][1] or key[0] or key[1], 'description': key[5][1], 'of': ''})
    return out


def _items(items):
    """The item numbers of a row in few words: 11-13, 26."""
    runs = []
    for item in items:
        if runs and item.isdigit() and runs[-1][1].isdigit() and int(item) == int(runs[-1][1]) + 1:
            runs[-1][1] = item
        else:
            runs.append([item, item])
    return ', '.join(low if low == high else f'{low}-{high}' for low, high in runs)


def _one_order_number(rows):
    """The rows with the bought parts that share an order number and a count on one: a gas spring drawn as a tube file and a rod file is bought once."""
    out, found = [], {}
    for row in rows:
        number = row.pop('number')
        first = found.get((number, row['quantity'])) if number and row['make_or_buy'] == 'buy' else None
        if first is None:
            out.append(row)
            if row['make_or_buy'] == 'buy':
                found[(number, row['quantity'])] = row
            continue
        first['item'] += row['item']
        first['description'] = ', '.join(dict.fromkeys(filter(None, [*first['description'].split(', '), *row['description'].split(', ')])))
        first['material'] = ', '.join(sorted({*first['material'].split(', '), *row['material'].split(', ')} - {''}))
    for row in out:
        row['item'] = _items(row['item'])
    return out


def build_rows(meshes, density=None, query=None, root=None):
    """(rows as dicts, the shop, notes): COLUMNS, and for studio/process_choice.py `offers`, the choices as (word, reason), `found`, how it is recognised, and `bodies`, the meshes of the row."""
    from mtstudio.kernel.geometry_cost import _category, shop_profile, stock_mm
    from mtstudio.kernel.geometry_export import part_columns, with_part_files, without_flats
    from mtstudio.kernel.mesh_origin import Roles
    from mtstudio.kernel.part_recognition import LABELS, recognise, stock_words
    from mtstudio.kernel.process_choices import choices_of, choices_text
    shop = shop_profile(query)
    meshes = without_flats(meshes)
    if root is not None and not any(mesh.get('part_file') for mesh in meshes):
        meshes = with_part_files(meshes, root)
    joined = {}
    for entry in _entries(meshes, density, root):
        joined.setdefault(entry['key'], []).append(entry)
    rows, roles = [], Roles(root or '.')
    for entries in joined.values():
        first, indices = entries[0], [index for entry in entries for index in entry['indices']]
        mesh = meshes[indices[0]]
        quantity = _placed(meshes, indices, roles) if first['count'] is None else sum(entry['count'] for entry in entries)
        found = recognise(mesh, shop, quantity * shop['quantity'], _category(mesh, root))
        if first['whole'] and found.process != 'bought':
            found = Recognised('bought', STATED, 'the whole unit is in a Bought folder')
        offers = [] if first['whole'] else choices_of(mesh, shop, quantity * shop['quantity'], _category(mesh, root), found)
        materials = sorted({str(meshes[index].get('material') or '') for index in indices} - {''})
        description = first['description'] if first['description'] != first['name'] else ''
        rows.append({'number': part_columns(mesh)[0], 'item': [entry['item'] for entry in entries], 'part': first['name'],
                     'description': '; '.join(filter(None, [description, f"piece of {first['of']}" if first['of'] else ''])),
                     'quantity': quantity, 'batch': quantity * shop['quantity'],
                     'make_or_buy': {'bought': 'buy', 'unclear': 'choose'}.get(found.process, 'make'), 'material': ', '.join(materials),
                     'process': found.said[:1].upper() + found.said[1:] if found.said else 'Bent from sheet' if (found.form or {}).get('kind') == 'bent' else LABELS[found.process],
                     'stock': stock_words(mesh, found, stock_mm(mesh) if found.process in ('sheet', 'machined', 'board') else ()),
                     'known': found.how, 'why': found.why, 'choices': choices_text(offers), 'offers': offers, 'found': found, 'bodies': [meshes[index] for index in indices], 'see': ' '.join(_see(mesh, found))})
    rows = _one_order_number(rows)
    beads = sum('Weld size' in (mesh.get('properties') or {}) and not mesh.get('reference_only') and not mesh.get('not_in_parts_list') for mesh in meshes)
    count = lambda word: sum(row['make_or_buy'] == word for row in rows)
    notes = [f'{len(rows)} different part(s): {count("make")} made, {count("buy")} bought, {count("choose")} to choose. {sum(row["quantity"] for row in rows)} in one product, {shop["quantity"]} product(s) made.']
    if beads:
        notes.append(f'Welding ({beads} beads): a joint, not a part. See the weld table.')
    if count('choose'):
        notes.append('Pick a process in the table and it is written to the MT code of the part, as its Process property. A part with no material needs one first.')
    return rows, shop, notes


def build_csv(meshes, density=None, query=None, root=None):
    rows, _, notes = build_rows(meshes, density, query, root)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows([[row[column] for column in COLUMNS] for row in rows])
    for note in notes:
        writer.writerow([f'# {note}'])
    return out.getvalue().encode('utf-8')
