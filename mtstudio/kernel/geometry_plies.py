"""A laminate of plies on a surface (gap audit 2026-12-13, TR-144): the ply table with material, thickness and angle, the area and mass of every ply, and the
solid the plies make together. Each ply is counted with the area of the surface it lies on; geometry_ply_drape.py drapes one ply and makes its flat pattern."""
from __future__ import annotations

import csv
import io

MM = 1000.0


def plies_of(rows):
    """[{name, material, thickness (m), angle (deg), density}] from lines `name|material|thickness|angle`."""
    from mtstudio.kernel import materials
    made = []
    for number, row in enumerate(rows or [], 1):
        cells = [cell.strip() for cell in str(row).split('|')]
        if len(cells) != 4:
            raise ValueError(f'Plies: line {number} needs name|material|thickness|angle, for example "P1|Aluminum|0.2 mm|45"')
        name, material, thickness, angle = cells
        found = materials.get(material)
        try:
            turn = float(angle.replace('deg', '').strip() or 0)
        except ValueError:
            raise ValueError(f'Plies: the angle of ply {number} is a number of degrees, not {angle!r}') from None
        try:
            thick = float(thickness.lower().replace('mm', '').strip()) / MM
        except ValueError:
            raise ValueError(f'Plies: the thickness of ply {number} is in mm, for example 0.2 mm, not {thickness!r}') from None
        if thick <= 0:
            raise ValueError(f'Plies: ply {number} needs a thickness')
        made.append({'name': name or f'P{number}', 'material': found['name'], 'thickness': thick, 'angle': turn, 'density': found['density']})
    if not made:
        raise ValueError('Plies: the ply table is empty. Give one line for each ply: name|material|thickness|angle')
    if len({ply['name'] for ply in made}) != len(made):
        raise ValueError('Plies: every ply needs its own name')
    return made


def op_ply_stack(raw):
    from mtstudio.kernel.geometry_thicken import op_thicken_surface
    plies, surface = plies_of(raw.get('plies')), raw['surface']
    from mtstudio.kernel.geometry_plastic_halves import area_of
    from mtstudio.kernel.geometry_thicken import recipe_face, surface_recipe
    area = area_of(recipe_face(surface_recipe(surface)))
    total = sum(ply['thickness'] for ply in plies)
    solid = op_thicken_surface({'surface': surface, 'thickness': total, 'side': raw.get('side') or 'normal'})
    masses = [area * ply['thickness'] * ply['density'] for ply in plies]
    heaviest = max(range(len(plies)), key=lambda k: masses[k])
    from mtstudio.kernel import materials
    solid['color'] = materials.get(plies[heaviest]['material'])['color']
    kinds = list(dict.fromkeys(ply['material'] for ply in plies))
    solid['material'] = kinds[0] if len(kinds) == 1 else 'Laminate'
    solid['density'] = sum(masses) / solid['volume']
    order = [f"{ply['angle']:g}" for ply in plies]
    solid['properties'] = {'Description': f"Laminate of {len(plies)} plies, {total * MM:g} mm", 'Lay-up': '/'.join(order),
                           **{f'Ply {k}': f"{ply['name']} | {ply['material']} | {ply['thickness'] * MM:g} mm | {ply['angle']:g} deg | {area * 1e6:.1f} mm2 | {mass * 1000:.3f} g"
                              for k, (ply, mass) in enumerate(zip(plies, masses), 1)}}
    said = []
    if [(p['material'], p['thickness'], p['angle'] % 180) for p in plies] != [(p['material'], p['thickness'], p['angle'] % 180) for p in reversed(plies)]:
        said.append('Plies: the lay-up is not the same from both sides, so the part can warp when it cures')
    if abs(solid['volume'] / (area * total) - 1) > 0.05:
        said.append(f"Plies: the surface is curved so much that the solid holds {(solid['volume'] / (area * total) - 1) * 100:+.0f} % against the ply areas. The masses use the area of the surface")
    if said:
        solid['warnings'] = said
    return {'solid': solid, 'mass': sum(masses), 'thickness': total}


def ply_table(meshes):
    """The ply table of every laminate as CSV."""
    out = io.StringIO()
    write = csv.writer(out)
    write.writerow(['Part', 'Ply', 'Name', 'Material', 'Thickness mm', 'Angle deg', 'Area mm2', 'Mass g'])
    found = False
    for index, mesh in enumerate(meshes):
        props, k = mesh.get('properties') or {}, 1
        while f'Ply {k}' in props and 'Lay-up' in props:
            name, material, thick, angle, area, mass = [cell.strip() for cell in props[f'Ply {k}'].split(' | ')]
            write.writerow([mesh.get('label') or mesh.get('id') or f'Part {index + 1}', k, name, material, *[value.split()[0] for value in (thick, angle, area, mass)]])
            found, k = True, k + 1
    if not found:
        raise ValueError('There is no laminate in the model: make one with Plies')
    return out.getvalue().encode('utf-8-sig')
