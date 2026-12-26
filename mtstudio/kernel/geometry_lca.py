"""A screening footprint of a model (audit PRD-036): kg CO2e per part in four stages, as EN 15804 names them.

    material (A1-3)     the part's mass x its material's co2_kg_kg (materials library, else the family's in Specs/lca.json, marked guessed)
    shaping (A1-3)      the electricity to make the part by its process (laser and brake, saw and weld, milling, printing, moulding) x the grid
    transport (A4)      the mass x distance_km x the freight factor of `mode` (truck, van, rail, sea, air)
    end of life (C)     the family's shares recycled, burnt and landfilled x their handling, and burning adds the fossil carbon x 44/12

Recycling's credit (module D: the new material it saves) is reported beside the total, not in it. The factors are in Specs/lca.json with their
source, which shows on every row: replace one with an EPD or database figure there and the rows say so. Parts with no material are listed and not
counted, so a total is never quietly too small. Packaging > LCA adds reuse, washing, trips and food waste for a container. Use is not counted.
"""
from __future__ import annotations

import csv
import io
import re

# typical cradle-to-gate kg CO2e per kg by family, in the order they are tried (composites before glass, PETG before PET)
FAMILIES = (('composite', r'fibre|fiber|gfrp|cfrp|composite', 8.0), ('stainless', r'stainless', 6.2), ('abs', r'\babs\b', 3.5), ('petg', r'petg', 3.0),
            ('pet', r'\bpet\b|terephthalate', 2.2), ('pc', r'polycarbonate|\bpc\b', 5.0), ('nylon', r'nylon|polyamide|\bpa\s?\d', 7.0), ('hdpe', r'hdpe|polyethylene', 1.9),
            ('pp', r'polypropylene|\bpp\b', 1.7), ('glass', r'glass', 1.1), ('steel', r'steel|iron', 1.9), ('aluminium', r'alumin', 8.2),
            ('paper', r'paper|card', 1.0), ('wood', r'wood|oak|pine|birch|plywood|bamboo', 0.5))
OTHER = 2.5


MODES = ('truck', 'van', 'rail', 'sea', 'air')
EOL_CHOICES = ('default', 'recycle', 'landfill', 'incinerate')


def factors():
    """Specs/lca.json (the built-in one, with the User Library's merged over it)."""
    from mtstudio.kernel.geometry_specs import optional_pack
    return optional_pack('lca.json') or {}


def family_of(name, pack=None):
    """The family entry of Specs/lca.json a material name falls in, else its `other` entry."""
    pack = factors() if pack is None else pack
    families = pack.get('families') or {}
    text = str(name or '').lower()
    for item in families.get('items') or []:
        if item.get('match') and re.search(item['match'], text):
            return item
    for family, pattern, value in FAMILIES:      # no pack: the built-in table
        if re.search(pattern, text):
            return {'name': family, 'co2_kg_kg': value, 'carbon': 0.0, 'eol': {'landfill': 1.0}, 'credit_kg_kg': 0.0}
    return families.get('other') or {'name': 'typical material', 'co2_kg_kg': OTHER, 'carbon': 0.0, 'eol': {'landfill': 1.0}, 'credit_kg_kg': 0.0}


def factor(name, root=None, pack=None):
    """(kg CO2e per kg, where it comes from) for a material name: the materials library's figure, else its family's."""
    from mtstudio.kernel import materials
    try:
        row = materials.get(name, root)
    except (ValueError, TypeError):
        row = {}
    if row.get('co2_kg_kg') is not None:
        return float(row['co2_kg_kg']), 'materials library' + (f" ({row['co2_source']})" if row.get('co2_source') else '')
    family = family_of(name, pack)
    source = ((pack if pack is not None else factors()).get('families') or {}).get('source')
    return float(family.get('co2_kg_kg', OTHER)), f"guessed: typical {family.get('name', 'material')}" + (f' ({source})' if source else '')


def options(query=None):
    """The footprint's settings from the query: distance_km (500), mode (truck), grid (kg CO2e per kWh: the pack's), eol (default: the family's
    shares; recycle, landfill or incinerate: all of it that way)."""
    query, pack = query or {}, factors()
    number = lambda key, default: float(query[key]) if str(query.get(key, '')).strip() else default
    mode = str(query.get('mode') or 'truck').lower()
    if mode not in MODES:
        raise ValueError('mode must be one of: ' + ', '.join(MODES))
    eol = str(query.get('eol') or 'default').lower()
    if eol not in EOL_CHOICES:
        raise ValueError('eol must be one of: ' + ', '.join(EOL_CHOICES))
    return {'distance_km': number('distance_km', 500.0), 'mode': mode, 'grid': number('grid', float((pack.get('power') or {}).get('grid_kg_kwh', 0.25))),
            'eol': eol, 'pack': pack}


def stages(mass, mesh, made_by, settings):
    """{shaping, transport, end_of_life, credit} kg CO2e of `mass` kg of a part made by `made_by`."""
    pack = settings['pack']
    family = family_of(mesh.get('material'), pack)
    shaping = mass * float((pack.get('shaping') or {}).get(made_by, (pack.get('shaping') or {}).get('other', 1.0))) * settings['grid']
    transport = mass / 1000 * settings['distance_km'] * float((pack.get('transport') or {}).get(settings['mode'], 0.107))
    handling = pack.get('end_of_life') or {'recycle': 0.05, 'landfill': 0.03, 'incinerate': 0.05}
    shares = family.get('eol') or {'landfill': 1.0}
    if settings['eol'] != 'default':
        shares = {settings['eol']: 1.0}
    total_share = sum(float(v) for v in shares.values()) or 1.0
    end = 0.0
    for fate, share in shares.items():
        part = mass * float(share) / total_share
        end += part * float(handling.get(fate, 0.03)) + (part * float(family.get('carbon', 0.0)) * 44 / 12 if fate == 'incinerate' else 0.0)
    credit = mass * float(shares.get('recycle', 0.0)) / total_share * float(family.get('credit_kg_kg', 0.0))
    return {'shaping': shaping, 'transport': transport, 'end_of_life': end, 'credit': credit, 'family': family.get('name', '')}


def lca_rows(meshes, density=None, root=None, query=None):
    from mtstudio.kernel.geometry_cost import _category, process_of, shop_profile
    from mtstudio.kernel.geometry_export import bom_groups, with_part_files, without_flats
    meshes = without_flats(meshes)
    if root is not None and not any(mesh.get('part_file') for mesh in meshes):
        meshes = with_part_files(meshes, root)
    settings = options(query)
    shop = shop_profile({key: value for key, value in (query or {}).items() if key in ('shop', 'quantity')})
    rows, bare = [], []
    for key, row in bom_groups(meshes, density):
        mesh = meshes[row['parts'][0]]
        part = key[5][0] or key[0] or key[1] or 'part'
        if not row['density']:
            bare.append(part)
            continue
        mass = row['volume'] * row['density'] * row['quantity']
        value, source = factor(mesh.get('material'), root, settings['pack'])
        made_by = process_of(mesh, shop, row['quantity'] * int(shop.get('quantity') or 1), _category(mesh, root))
        more = stages(mass, mesh, made_by, settings)
        material = mass * value
        rows.append({'part': part, 'quantity': row['quantity'], 'material': mesh.get('material') or '', 'mass_kg': mass, 'co2_kg_per_kg': value,
                     'material_co2_kg': material, 'process': made_by, 'shaping_co2_kg': more['shaping'], 'transport_co2_kg': more['transport'],
                     'end_of_life_co2_kg': more['end_of_life'], 'recycling_credit_kg': more['credit'],
                     'co2_kg': material + more['shaping'] + more['transport'] + more['end_of_life'], 'factor_source': source})
    return rows, bare


def lca_csv(meshes, density=None, root=None, query=None):
    rows, bare = lca_rows(meshes, density, root, query)
    settings = options(query)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    columns = ['part', 'quantity', 'material', 'mass_kg', 'co2_kg_per_kg', 'material_co2_kg', 'process', 'shaping_co2_kg', 'transport_co2_kg',
               'end_of_life_co2_kg', 'co2_kg', 'recycling_credit_kg', 'factor_source']
    writer.writerow(columns)
    g = lambda value: f'{value:.4g}'
    for row in rows:
        writer.writerow([row['part'], row['quantity'], row['material'], g(row['mass_kg']), f"{row['co2_kg_per_kg']:.3g}", g(row['material_co2_kg']), row['process'],
                         g(row['shaping_co2_kg']), g(row['transport_co2_kg']), g(row['end_of_life_co2_kg']), g(row['co2_kg']), g(row['recycling_credit_kg']), row['factor_source']])
    total = lambda key: g(sum(r[key] for r in rows))
    writer.writerow(['TOTAL', '', '', total('mass_kg'), '', total('material_co2_kg'), '', total('shaping_co2_kg'), total('transport_co2_kg'),
                     total('end_of_life_co2_kg'), total('co2_kg'), total('recycling_credit_kg'), ''])
    pack = settings['pack']
    writer.writerow([f"# Cradle to grave without use: material and shaping (A1-3), {settings['distance_km']:g} km by {settings['mode']} (A4), end of life (C: "
                     + ('each family\'s usual shares' if settings['eol'] == 'default' else f"all {settings['eol']}") + '). Recycling credit (D) is beside the total, not in it.'])
    for key in ('transport', 'power', 'shaping', 'end_of_life'):
        if (pack.get(key) or {}).get('source'):
            writer.writerow([f"# {pack[key].get('label', key)}: {pack[key]['source']}"])
    if bare:
        writer.writerow([f'# {len(bare)} part(s) have no material and are not counted: {", ".join(bare[:6])}'])
    return out.getvalue().encode('utf-8')
