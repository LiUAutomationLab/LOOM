"""The ways a part could be made (Production > Build, step 2, 2026-12-24): up to three that suit its shape, its material and the batch, each with its
reason in one line, and Bought. The limits (how thick the laser cuts, which punches there are) are the shop's own: Specs/shop.json.

A choice is a word the part's Process property may hold (part_recognition.WORDS). Nothing is written here: studio/process_choice.py writes the one a
person picks into the MT code."""
from __future__ import annotations

from collections import Counter

from mtstudio.kernel.part_recognition import STATED, WOOD, recognise

BOUGHT = ('Bought', 'from a supplier, not made here')
MOST = 3


def _holes(form):
    count = len(form.get('holes_mm') or ())
    return 'the outline and its hole in one go' if count == 1 else f'the outline and its {count} holes in one go' if count else 'the outline in one go'


def _punch(form, shop, made):
    """Why the shop could punch this flat part, or '': it has a punch for every hole, no hole is smaller than the sheet is thick, and there are enough."""
    holes, thick = form.get('holes_mm') or [], form['thickness']
    tools = [float(size) for size in shop.get('punch_tools_mm') or []]
    if not holes or not tools or thick > float(shop.get('punch_max_mm') or 0):
        return ''
    if min(holes) < thick * float(shop.get('punch_least_hole') or 1) or any(min(abs(hole - size) for size in tools) > 0.05 for hole in holes):
        return ''
    most = max(Counter(round(hole, 1) for hole in holes).values()) * made
    if most < float(shop.get('punch_from_holes') or 0):
        return ''
    return f'{most:g} equal holes in the batch and the shop has the punch; the outline is sheared'


def _flat_metal(form, shop, made):
    thick, laser_max = form['thickness'], float(shop.get('laser_max_mm') or 20)
    laser = [('Laser cut', _holes(form))] if thick <= laser_max else []
    punch = _punch(form, shop, made)
    slow = 'no heat at the edge, slower than laser' if laser else f'{thick:.3g} mm is more than the {laser_max:g} mm the laser cuts'
    water = [('Waterjet cut', slow)] if thick <= float(shop.get('waterjet_max_mm') or 100) else []
    return [*laser, *([('Punched', punch)] if punch else []), *water, ('Machined', 'when the edges or holes need close tolerances')]


def choices_of(mesh, shop, made=1, category='', found=None):
    """[(word, reason)] for a part, the most suitable first; [] when the MT code or the project's folders leave no choice. `found` is what
    recognise said of it, when it is known."""
    properties = {name: value for name, value in (mesh.get('properties') or {}).items() if name != 'Process'}
    mesh = {**mesh, 'properties': properties}
    if found is None or found.said:      # what it would be without the choice made before
        found = recognise(mesh, shop, made, category)
    if found.process == 'bought':
        return []
    name = str(mesh.get('material') or '')
    if isinstance(mesh.get('sheet'), dict):
        thick = float(mesh['sheet'].get('thickness') or 0) * 1000
        return [*_flat_metal({'thickness': thick}, shop, made)[:-1][:MOST], BOUGHT] if thick else [BOUGHT]
    if found.process == 'frame' and found.how == STATED:
        return [('Sawn', 'a member cut to its length'), BOUGHT]
    if not name:
        return [BOUGHT]
    form = found.form
    many = made >= float(shop.get('mould_from_quantity') or 1000)
    if found.process in ('printed', 'moulded'):
        first, second = ('3D printed', 'no tool to pay for, good for a few'), ('Moulded', f'pays for its mould from about {float(shop.get("mould_from_quantity") or 1000):g} made')
        out = [second, first] if many else [first, second]
        return [*out, ('Machined', 'cut from a block, closer tolerances than a print'), BOUGHT]
    wood = bool(WOOD.search(name)) and str(category).lower() not in ('composite', 'polymer')
    if not wood and found.process not in ('sheet', 'frame', 'machined') and 'metal' not in found.why:
        return [BOUGHT]      # glass, foam: no rule here knows it
    if wood and form and form['kind'] == 'flat':
        out = [('Sawn from board', 'straight edges, cut to size'), ('CNC routed', 'holes and curved edges in one go')]
        if form['thickness'] <= float(shop.get('laser_wood_max_mm') or 10):
            out.append(('Laser cut', 'thin enough for the laser; it darkens the edge'))
    elif wood and form:
        out = [('Turned', 'round, made on a lathe'), ('Sawn', 'from round bar, cut to length')] if form['round'] else [('Sawn', 'cut to length from bar'), ('CNC routed', 'when it has slots or shaped ends')]
    elif wood:
        out = [('CNC routed', 'its shape is neither flat nor one section')]
    elif form and form['kind'] == 'bent':
        out = [('Bent from sheet', f"cut flat, then {form['bends']} bend{'' if form['bends'] == 1 else 's'}"), ('Machined', 'milled from a block'), ('Welded', 'when it is built from several pieces')]
    elif form and form['kind'] == 'flat':
        out = _flat_metal(form, shop, made)
    elif form:
        out = [('Sawn', 'cut to length from ' + ('bar' if form['solid'] else 'tube or profile')), ('Turned', 'round, when its ends or diameter need work') if form['round'] else ('Machined', 'when it has slots or shaped ends')]
    else:
        milled = ('Machined', 'milled from a block')
        bent = ('Bent from sheet', 'when it has one thickness all over')
        other = ('Cast', 'a large batch pays for the pattern') if many else ('Welded', 'when it is built from several pieces')
        out = [bent, other, milled] if found.process == 'unclear' else [milled, bent, other]
    return [*out[:MOST], BOUGHT]


def choices_text(choices):
    """'Laser cut: the outline in one go | Waterjet cut: ...', as the Build table's `choices` column holds them."""
    return ' | '.join(f'{word}: {why}' for word, why in choices)


def places_of(meshes, indices, source_path, root):
    """[(file, step)]: where the Process property of these bodies is written, the last step inside the part's own file that made each of them.
    A body of the open model itself is written in the model."""
    from mtstudio.kernel.mesh_origin import Roles, chain_of, last_name, part_link
    roles, out = Roles(root), []
    for index in indices:
        chain = chain_of(meshes[index])
        link = part_link(meshes[index], roles)
        if link is None or str(link.get('source_path') or '').startswith('Standard Library/'):
            link = chain[-1] if chain else None      # made by the model itself, or by a sub-assembly: the innermost file that is not the library's
            link = next((row for row in chain if not str(row.get('source_path') or '').startswith('Standard Library/')), link)
        at = chain.index(link) if link is not None else 0
        if not at:
            raise ValueError('This part has no step in the MT code to write the process on.')
        own = str(link.get('instance_path') or '')
        inside = [row for row in chain[:at] if str(row.get('instance_path') or '').startswith(own + '.')]
        if not inside:
            raise ValueError('This part has no step in the MT code to write the process on.')
        place = (str(link['source_path']), last_name(inside[-1]['instance_path']))
        if place not in out:
            out.append(place)
    return out
