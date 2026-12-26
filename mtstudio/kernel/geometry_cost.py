"""Production cost from the model (Production > Cost; export `cost`; agents: fabrication.cost and table.read cost).

Every part gets a process: sheet (laser cut, pierces, bends), frame (saw cuts, bought from bars), machined (stock box, removed volume, holes), printed
(volume and supports), moulded (cycle time from the wall, the tool shared over the quantity), board (wood sawn to size) or bought, other and unclear
(material only). Which one is worked out in part_recognition: a part's `Process` property (SetProperty) chooses it by hand. The rates are a shop profile: `Standard Library/Specs/shop.json`, with your own shops in `User Library/Specs/shop.json`
(see geometry_specs), and any number of the profile can be given in the query to try another value. Material prices come from the materials library
(cost_usd_kg, turned into the shop's currency by usd_rate); a material with no price there takes the shop's material_per_kg, and the row says so.

`quantity` is how many products are made (the batch): set-up is shared over it, the mould tool over every moulded part made, and bars are bought for all.
Every cost is an estimate for orientation, never a quote.
"""
from __future__ import annotations

import csv
import io
import math
import re

PROCESSES = ('sheet', 'frame', 'board', 'machined', 'printed', 'moulded', 'bought', 'other', 'unclear')
NUMBER_KEYS = ('usd_rate', 'quantity', 'material_per_kg', 'laser_per_m', 'pierce', 'bend', 'weld_per_m', 'saw_cut', 'machining_per_h', 'removal_cm3_min',
               'hole_min', 'print_per_h', 'print_cm3_h', 'support_share', 'moulding_per_h', 'mould_tool', 'mould_from_quantity', 'runner_share',
               'overhead', 'kerf_mm', 'saw_kerf_mm', 'bar_mm', 'sheet_max_mm', 'laser_max_mm', 'laser_wood_max_mm', 'waterjet_max_mm', 'punch_max_mm', 'punch_least_hole', 'punch_from_holes', 'max_rpm')
COLUMNS = ['item', 'part', 'quantity', 'mass_kg', 'material_cost', 'cut_length_m', 'pierces', 'bends', 'laser_cost', 'bend_cost', 'weld_length_m', 'weld_cost',
           'line_total', 'stock_mm', 'process', 'material', 'bought_kg', 'price_per_kg', 'price_source', 'saw_cost', 'machining_cost', 'print_cost',
           'moulding_cost', 'setup_cost', 'overhead_cost', 'time_min']


def shops():
    """{name: profile} of every shop: the built-in ones and those of User Library/Specs/shop.json."""
    from mtstudio.kernel.geometry_specs import optional_pack
    return optional_pack('shop.json') or {'default': {}}


def shop_profile(query=None):
    """The shop to price with: `shop` in the query names it (default: 'default'), and any number of the profile given in the query replaces it.
    Every missing value is the built-in default's."""
    query = query or {}
    every = shops()
    base = dict(every.get('default') or {})
    name = str(query.get('shop') or 'default')
    if name not in every:
        raise ValueError(f'There is no shop called {name!r}: ' + ', '.join(sorted(every)))
    profile = {**base, **every[name], 'name': name}
    profile['setup'] = {**(base.get('setup') or {}), **(every[name].get('setup') or {})}
    for key in NUMBER_KEYS:
        if query.get(key) not in (None, ''):
            try:
                profile[key] = float(query[key])
            except (TypeError, ValueError):
                raise ValueError(f'{key} must be a number')
            if profile[key] < 0:
                raise ValueError(f'{key} cannot be below 0')
    for key, value in query.items():      # setup_<process> and layer_<OUR NAME> change one entry of the set-up costs or the DXF layer map
        if str(key).startswith('setup_') and value not in (None, ''):
            try:
                profile['setup'][str(key)[6:]] = max(0.0, float(value))
            except (TypeError, ValueError):
                raise ValueError(f'{key} must be a number')
        elif str(key).startswith('layer_') and str(value or '').strip():
            profile['dxf_layers'] = {**(profile.get('dxf_layers') or {}), str(key)[6:]: str(value).strip()[:31]}
    profile['quantity'] = max(1, int(round(float(profile.get('quantity') or 1))))
    return profile


def length_mm(text):
    """A length property ('350 mm', '0.35 m', '35 cm', '2 in', or a bare number in mm) in millimetres; None when it is not a length."""
    match = re.match(r'\s*([-+]?[0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?)\s*([a-zA-Z"]*)', str(text or ''))
    if not match:
        return None
    value, unit = float(match.group(1)), match.group(2).lower()
    scale = {'': 1.0, 'mm': 1.0, 'cm': 10.0, 'm': 1000.0, 'in': 25.4, '"': 25.4, 'ft': 304.8}.get(unit)
    return None if scale is None else value * scale


def _shape(mesh):
    from mtstudio.kernel.geometry_kernel import shape_of
    return shape_of(mesh)


def _area_m2(mesh):
    try:
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(_shape(mesh), props)
        return props.Mass()
    except Exception:
        return 0.0


def process_of(mesh, shop, made, category=''):
    """The process a part is made by (part_recognition.recognise): what its MT code says, else what its shape and material tell."""
    from mtstudio.kernel.part_recognition import recognise
    return recognise(mesh, shop, made, category).process


def _cut_and_pierces(mesh):
    """(cut length mm, pierces) of a sheet part's flat pattern: one pierce for the outline and one for every inner loop."""
    from mtstudio.kernel.geometry_sheet import _flat_drawing
    length = 0.0
    for item in _flat_drawing(mesh):
        if item[0] == 'line':
            length += math.dist(item[1], item[2])
        elif item[0] == 'circle':
            length += 2 * math.pi * item[2]
        elif item[0] == 'arc':
            length += item[2] * math.radians((item[4] - item[3]) % 360 or 360)
    try:
        from mtstudio.kernel.geometry_make_exports import _face_wires, _flat_face
        pierces = len(_face_wires(_flat_face(mesh)[0]))
    except (ValueError, KeyError, TypeError):
        pierces = 1 + sum(1 for item in _flat_drawing(mesh) if item[0] == 'circle')
    return length, pierces


def stock_mm(mesh):
    """(length, width, thickness) in mm a part is cut from: its Stock size property, a sheet part's flat blank, or its smallest box (Bnd_OBB)."""
    given = (mesh.get('properties') or {}).get('Stock size')
    if given:
        numbers = [float(n) for n in re.findall(r'[0-9]+(?:\.[0-9]+)?', str(given))[:3]]
        if len(numbers) == 3:
            return tuple(numbers)
    try:
        from mtstudio.kernel.ops.make import stock_mm as box_mm
        if isinstance(mesh.get('sheet'), dict):
            from mtstudio.kernel.geometry_sheet import _flat_shape
            return tuple(box_mm(_flat_shape(mesh)))
        return tuple(box_mm(_shape(mesh)))
    except (ValueError, KeyError, TypeError):
        return ()


def stock_text(mesh):
    sizes = stock_mm(mesh)
    return ' x '.join(f'{round(value, 1):g}' for value in sizes)   # to 0.1 mm: a box turned with the part carries float noise (33.702)


def bar_ratios(meshes, quantity):
    """{stock: bought length / used length} of the frame members when the bars are bought for `quantity` products (geometry_frame.bar_plan)."""
    from mtstudio.kernel.geometry_frame import bar_plan
    try:
        plans = bar_plan(meshes, quantity)
    except ValueError:
        return {}
    return {stock: (count * bar) / used if used else 1.0 for (stock, bar, kerf), (count, used, _) in plans.items()}


def _category(mesh, root):
    try:
        from mtstudio.kernel import materials
        return materials.get(mesh.get('material'), root).get('category') if mesh.get('material') else ''
    except ValueError:
        return ''


def _price(mesh, root, shop):
    """(price per kg in the shop's currency, where it came from)."""
    name = mesh.get('material')
    if not name:
        return 0.0, 'no material'
    try:
        from mtstudio.kernel import materials
        usd = materials.get(name, root).get('cost_usd_kg')
    except ValueError:
        usd = None
    if usd is None:
        return float(shop.get('material_per_kg') or 0.0), 'shop default (no price in the materials library)'
    return float(usd) * float(shop.get('usd_rate') or 1.0), 'materials library'


def weld_run_mm(meshes):
    """Total length of the weld beads of the model in mm, and the beads' count."""
    total, count = 0.0, 0
    for mesh in meshes:
        properties = mesh.get('properties') or {}
        if 'Weld size' in properties:
            count += 1
            total += length_mm(properties.get('Weld length')) or 0.0
    return total, count


def cost_rows(meshes, density=None, query=None, root=None):
    """(rows as dicts in COLUMNS, the shop, notes): one row per bill-of-materials line, a Welding row for the weld beads, then the totals."""
    from mtstudio.kernel.geometry_export import bom_groups, with_part_files, without_flats
    from mtstudio.kernel.part_recognition import recognise
    shop = shop_profile(query)
    made = shop['quantity']
    flats = len(meshes) - len(without_flats(meshes))
    meshes = without_flats(meshes)
    if root is not None and not any(mesh.get('part_file') for mesh in meshes):
        meshes = with_part_files(meshes, root)      # the same lines as the bill of materials, and the folder each part is in
    groups = bom_groups(meshes, density)
    bars = bar_ratios(meshes, made)
    overhead = float(shop.get('overhead') or 0.0)
    rows, notes, unpriced, used = [], [], [], []
    for number, (key, row) in enumerate(groups, 1):
        mesh = meshes[row['parts'][0]]
        quantity = row['quantity']
        found = recognise(mesh, shop, quantity * made, _category(mesh, root))
        process, form = found.process, found.form or {}
        dens = row['density'] or 0.0
        net = row['volume'] * dens
        price, source = _price(mesh, root, shop)
        if not dens:
            unpriced.append(key[5][0] or key[0] or key[1] or f'line {number}')
        stock = stock_mm(mesh)
        bought = net
        cut = pierces = bends = 0
        laser = bend = saw = machining = printing = moulding = minutes = 0.0
        properties = mesh.get('properties') or {}
        if process == 'sheet' and isinstance(mesh.get('sheet'), dict):
            try:
                cut_mm, pierces = _cut_and_pierces(mesh)
            except (ValueError, KeyError, TypeError):
                cut_mm, pierces = 0.0, 1
            cut, bends = cut_mm / 1000, len(mesh['sheet'].get('bends') or [])
            laser, bend = cut * shop['laser_per_m'] + pierces * shop['pierce'], bends * shop['bend']
            if len(stock) == 3 and dens:
                bought = stock[0] * stock[1] * stock[2] * 1e-9 * dens   # the rectangular blank
        elif process == 'sheet':      # a plain flat part: cut along the outline of its face
            cut, pierces, bends = form.get('cut_mm', 0.0) / 1000, form.get('pierces', 1), form.get('bends', 0)
            bend = bends * shop['bend']
            laser = cut * shop['laser_per_m'] + pierces * shop['pierce']
            if len(stock) == 3 and dens and form.get('kind') != 'bent':      # the box round a bent part is not its blank
                bought = stock[0] * stock[1] * stock[2] * 1e-9 * dens
        elif process == 'board':
            saw = 4 * shop['saw_cut']
            if len(stock) == 3 and dens:
                bought = stock[0] * stock[1] * stock[2] * 1e-9 * dens
        elif process == 'frame':
            saw = 2 * shop['saw_cut']
            bought = net * bars.get(properties.get('Stock'), 1.0)
        elif process == 'machined':
            if len(stock) == 3:
                box = stock[0] * stock[1] * stock[2] * 1e-9
                bought = box * dens
                removed_cm3 = max(0.0, box - row['volume']) * 1e6
                minutes = removed_cm3 / max(shop['removal_cm3_min'], 1e-9) + len(mesh.get('holes') or []) * shop['hole_min']
                machining = minutes / 60 * shop['machining_per_h']
        elif process == 'printed':
            bought = net * (1 + shop['support_share'])
            minutes = row['volume'] * 1e6 * (1 + shop['support_share']) / max(shop['print_cm3_h'], 1e-9) * 60
            printing = minutes / 60 * shop['print_per_h']
        elif process == 'moulded':
            bought = net * (1 + shop['runner_share'])
            area = _area_m2(mesh)
            wall_mm = 2 * row['volume'] / area * 1000 if area else 2.0   # a thin-walled part: volume = area / 2 x wall
            seconds = 2.0 * wall_mm ** 2 + 5.0   # cooling grows with the square of the wall, plus opening and ejecting
            minutes = seconds / 60
            moulding = minutes / 60 * shop['moulding_per_h'] + shop['mould_tool'] / max(quantity * made, 1)
        weld_mm = (length_mm(properties.get('Weld length')) or 0.0) if 'Weld size' not in properties else 0.0
        weld = weld_mm / 1000
        welding = weld * shop['weld_per_m']
        material = bought * price
        used.append(process)
        setup = 0.0   # set-up is once per process and batch: its own row below
        each = material + laser + bend + saw + machining + printing + moulding + welding
        extra = each * overhead
        line = (each + extra) * quantity
        rows.append({'item': number, 'part': key[5][0] or key[0] or key[1] or 'part', 'quantity': quantity, 'mass_kg': f'{net * quantity:.4g}',
                     'material_cost': f'{material * quantity:.4g}', 'cut_length_m': f'{cut:.4g}', 'pierces': pierces, 'bends': bends,
                     'laser_cost': f'{laser * quantity:.4g}', 'bend_cost': f'{bend * quantity:.4g}', 'weld_length_m': f'{weld:.4g}', 'weld_cost': f'{welding * quantity:.4g}',
                     'line_total': f'{line:.4g}', 'stock_mm': f"{form['thickness']:.4g} mm sheet" if form.get('kind') == 'bent' else stock_text(mesh), 'process': process, 'material': mesh.get('material') or '',
                     'found': found, 'mesh': mesh, 'description': key[5][1],
                     'bought_kg': f'{bought * quantity:.4g}', 'price_per_kg': f'{price:.4g}', 'price_source': source, 'saw_cost': f'{saw * quantity:.4g}',
                     'machining_cost': f'{machining * quantity:.4g}', 'print_cost': f'{printing * quantity:.4g}', 'moulding_cost': f'{moulding * quantity:.4g}',
                     'setup_cost': f'{setup * quantity:.4g}', 'overhead_cost': f'{extra * quantity:.4g}', 'time_min': f'{minutes * quantity:.4g}'})
    for process in dict.fromkeys(used):   # one set-up per process for the whole batch (programming, the brake's tools, the mould in the press)
        setup = float((shop.get('setup') or {}).get(process, 0.0)) / made
        if setup:
            rows.append({**{column: '' for column in COLUMNS}, 'item': len(rows) + 1, 'part': f'Set-up: {process}', 'quantity': 1, 'process': process,
                         'setup_cost': f'{setup:.4g}', 'overhead_cost': f'{setup * overhead:.4g}', 'line_total': f'{setup * (1 + overhead):.4g}'})
    run, beads = weld_run_mm(meshes)
    if beads:
        welding = run / 1000 * shop['weld_per_m']
        extra = welding * overhead
        rows.append({**{column: '' for column in COLUMNS}, 'item': len(rows) + 1, 'part': f'Welding ({beads} beads)', 'quantity': 1, 'weld_length_m': f'{run / 1000:.4g}',
                     'weld_cost': f'{welding:.4g}', 'overhead_cost': f'{extra:.4g}', 'line_total': f'{welding + extra:.4g}', 'process': 'weld'})
    if unpriced:
        notes.append(f'{len(unpriced)} line(s) have no material, so their material is not priced: {", ".join(unpriced[:6])}. Give them a material.')
    if flats:
        notes.append(f'{flats} flat pattern{"s" * (flats > 1)} not counted: the same part as the folded one')
    guessed = sorted({row['material'] for row in rows if row.get('price_source', '').startswith('shop default')})
    unclear = [str(row['part']) for row in rows if row['process'] == 'unclear']
    if unclear:
        notes.append(f'{len(unclear)} line(s) have no clear process, so only their material is counted: {", ".join(unclear[:6])}. Choose one in Production > Build.')
    if guessed:
        notes.append('No price in the materials library for ' + ', '.join(guessed) + f': priced at the shop default {shop["material_per_kg"]:g} per kg.')
    return rows, shop, notes


def cost_estimate(meshes, density=None, rates=None, query=None, root=None):
    """CSV cost estimate (see the module text). `rates` (the old name) are numbers of the shop profile to change."""
    query = {**(query or {}), **(rates or {})}
    rows, shop, notes = cost_rows(meshes, density, query, root)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([row.get(column, '') for column in COLUMNS])
    total = sum(float(row['line_total'] or 0) for row in rows)
    minutes = sum(float(row['time_min'] or 0) for row in rows)
    made = shop['quantity']
    writer.writerow(['', 'TOTAL', '', '', '', '', '', '', '', '', '', '', f'{total:.4g}', '', '', '', '', '', '', '', '', '', '', '', '', f'{minutes:.4g}'])
    if made > 1:
        writer.writerow(['', f'BATCH of {made}', '', '', '', '', '', '', '', '', '', '', f'{total * made:.4g}', '', '', '', '', '', '', '', '', '', '', '', '', f'{minutes * made:.4g}'])
    writer.writerow([f'# {shop.get("currency", "")} · shop {shop["name"]} · {made} made · an estimate for orientation, never a quote'])
    for note in notes:
        writer.writerow([f'# {note}'])
    return out.getvalue().encode('utf-8')


DXF_LOOK = {   # our layer: (ACI colour, line type): what laser and brake software expect by default
    'CUT': (1, 'CONTINUOUS'), 'BEND': (3, 'DASHED'), 'BEND_UP': (3, 'DASHED'), 'BEND_DOWN': (5, 'DASHED'),
    'LABEL': (7, 'CONTINUOUS'), 'ETCH': (6, 'CONTINUOUS'), 'KERF': (1, 'CONTINUOUS'), 'OUTLINE': (1, 'CONTINUOUS')}


def shop_dxf(data, profile=None):
    """The DXF the shop asked for, written by ezdxf (Production tools): layers renamed by the shop's dxf_layers, each layer with its colour and line
    type (cut red and solid, bend lines dashed), millimetre units in the header ($INSUNITS 4), and the DXF version the shop names (dxf_version,
    default R2010; R12 for old machines). Without ezdxf the layers are only renamed (rename_dxf_layers)."""
    profile = profile or {}
    mapping = profile.get('dxf_layers') or {}
    try:
        import io
        import ezdxf
        from ezdxf import recover
    except ImportError:
        return rename_dxf_layers(data, mapping)
    try:
        doc, auditor = recover.read(io.BytesIO(data))
    except Exception:
        return rename_dxf_layers(data, mapping)
    version = str(profile.get('dxf_version') or 'R2010').upper()
    if version not in ezdxf.const.versions_supported_by_save and version not in ('R12', 'R2000', 'R2004', 'R2007', 'R2010', 'R2013', 'R2018'):
        version = 'R2010'
    out = ezdxf.new(version, setup=['linetypes'])
    import logging
    logging.getLogger("ezdxf").setLevel(logging.ERROR)   # "units not exported for R12" is expected
    out.units = 4                                     # millimetres
    out.header['$MEASUREMENT'] = 1
    renames = {str(k): str(v).strip()[:31] for k, v in mapping.items() if str(v).strip()}
    space = out.modelspace()
    used = set()
    for entity in doc.modelspace():
        layer = entity.dxf.get('layer', '0')
        target = renames.get(layer, layer)
        if target not in used:
            used.add(target)
            colour, linetype = DXF_LOOK.get(layer, (7, 'CONTINUOUS'))
            if target not in out.layers:
                out.layers.add(target, color=colour, linetype=linetype if linetype in out.linetypes else 'CONTINUOUS')
        copy = entity.copy() if entity.dxftype() in ('LINE', 'CIRCLE', 'ARC', 'LWPOLYLINE', 'POLYLINE', 'TEXT', 'SPLINE', 'POINT', 'ELLIPSE') else None
        if copy is None:
            continue
        if version == 'R12' and copy.dxftype() in ('LWPOLYLINE', 'SPLINE', 'ELLIPSE'):
            continue                                  # R12 has none of these: our writers only make lines, circles, arcs and text
        copy.dxf.layer = target
        copy.dxf.color = 256                          # by layer
        space.add_entity(copy)
    stream = io.StringIO()
    out.write(stream)
    return stream.getvalue().encode('ascii', 'replace')


def rename_dxf_layers(data, mapping):
    """An ASCII DXF with its layers renamed by the shop's dxf_layers ({our name: the shop's name}); unchanged when the map renames nothing."""
    renames = {str(k): str(v) for k, v in (mapping or {}).items() if str(k) != str(v) and str(v).strip()}
    if not renames:
        return data
    lines = data.decode('ascii', 'replace').split('\n')
    for i in range(1, len(lines)):
        if lines[i - 1].strip() in ('8', '2') and lines[i].strip() in renames:   # an entity's layer (8) or a LAYER table entry's name (2)
            lines[i] = renames[lines[i].strip()]
    return '\n'.join(lines).encode('ascii', 'replace')
