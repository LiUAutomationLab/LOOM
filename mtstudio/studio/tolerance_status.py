"""Which faces of a part have their tolerances, shown as colours (dimensioning audit DM-147).

A face is done when both its place and its own size are held: by a datum, by a surface profile with datums, by a size with a tolerance, or for a round
face by a tolerance on its diameter together with one on its place. Which face a toleranced size holds is found by making the size a little larger and
looking at which faces went with it, so it is true of the part as built."""
from __future__ import annotations

import math

COLOURS = {'none': '#b9bec7', 'part': '#e0a233', 'full': '#3aa05a'}
WORDS = {'none': 'General tolerance only', 'part': 'Partly toleranced', 'full': 'Fully toleranced'}
PLACE = {'position', 'concentricity', 'symmetry', 'runout', 'total runout'}
REACH = 2e-5


def _line(row):
    """Where a flat face lies along its own direction, or the point of a round face's axis nearest the origin."""
    if row.get('type') == 'plane':
        return [sum(a * b for a, b in zip(row['normal'], row['centre_m']))]
    if row.get('type') == 'cylinder':
        along = sum(a * b for a, b in zip(row['axis_point_m'], row['axis']))
        return [p - along * d for p, d in zip(row['axis_point_m'], row['axis'])]
    return None


def held_by_sizes(shape, changed) -> dict[int, set]:
    """{face number: {'size', 'place'}} of the faces that are not where they were, or not as large, in the other build of the part. Empty when the two
    builds do not have the same faces, because then no face can be matched with another."""
    from mtstudio.kernel.geometry_measure import describe
    from mtstudio.kernel.geometry_surface_quality import faces
    before, after = [[describe('face', face) for face in faces(item)] for item in (shape, changed)]
    if [row.get('type') for row in before] != [row.get('type') for row in after]:
        return {}
    out = {}
    for index, (old, new) in enumerate(zip(before, after)):
        a, b = _line(old), _line(new)
        if a is None or b is None:
            continue
        if math.dist(a, b) > 1e-8:
            out.setdefault(index, set()).add('place')
        if abs(old.get('radius_m', 0) - new.get('radius_m', 0)) > 1e-8:
            out.setdefault(index, set()).add('size')
    return out


def verdict(kind: str, marks: list[dict], sizes: set) -> tuple[str, list[str]]:
    """(none | part | full, what holds it) of one face."""
    why = [f'Datum {row["letter"]}' if row['kind'] == 'datum' else row['text'] for row in marks] + [{'place': 'Place by a size', 'size': 'Diameter by a size'}[key] for key in sorted(sizes)]
    if not why:
        return 'none', []
    names = {row.get('characteristic') for row in marks}
    profiled = any(row.get('characteristic') == 'surface profile' and row.get('datums') for row in marks)
    datum = any(row['kind'] == 'datum' for row in marks)
    if profiled:
        return 'full', why
    if kind == 'cylinder':
        return ('full' if 'size' in sizes and (datum or 'place' in sizes or names & PLACE) else 'part'), why
    return ('full' if datum or 'place' in sizes or names & PLACE else 'part'), why


def tolerance_status(root, path, bodies, source):
    from mtstudio.kernel.geometry_measure import _gap, _vertex, describe
    from mtstudio.kernel.geometry_part_colours import _face_area
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh, faces
    from mtstudio.studio.size_tolerances import for_drawing
    from mtstudio.studio.studio_analysis import _bodies, _overlay_mesh
    rows, said = for_drawing(root, path, source)
    trials = [(row['name'], {label: shape for _, label, _, shape in _bodies(row['meshes'], None)[0]}) for row in rows if row['tolerance'] and row['meshes']]
    meshes, table, area, unmatched = [], [], dict.fromkeys(COLOURS, 0.0), set()
    for body, label, mesh, shape in bodies:
        every, held = faces(shape), {}
        for name, other in trials:
            if label not in other:
                continue
            found = held_by_sizes(shape, other[label])
            if not found:
                unmatched.add(name)
            for index, how in found.items():
                held.setdefault(index, set()).update(how)
        marks = {}
        for row in mesh.get('face_marks') or []:
            if row['kind'] == 'finish':
                continue
            at = _vertex(row['point'])
            near = min(range(len(every)), key=lambda index: _gap(at, every[index]), default=None)
            if near is not None and _gap(at, every[near]) <= REACH:
                marks.setdefault(near, []).append(row)
        states = []
        for index, face in enumerate(every):
            kind = describe('face', face).get('type')
            state, why = verdict(kind, marks.get(index, []), held.get(index, set()))
            states.append(state)
            size = _face_area(face)
            area[state] += size
            table.append({'body': label, 'face': f'{index + 1} ({kind or "free form"})', 'state': WORDS[state], 'by': ', '.join(why) or '-', 'area_m2': size})
        order = list(COLOURS)
        meshes.append(_overlay_mesh(body, analysis_mesh(shape, lambda node: float(order.index(states[node.face_index])))))
    count = {key: sum(row['state'] == WORDS[key] for row in table) for key in COLOURS}
    table.sort(key=lambda row: [WORDS[key] for key in COLOURS].index(row['state']))
    legend = {'type': 'bands', 'label': 'Tolerances on the faces', 'unit': '', 'bands': [
        {'upto': upto, 'color': COLOURS[key], 'label': WORDS[key]} for key, upto in zip(COLOURS, (0.5, 1.5, None))]}
    return {'title': 'Tolerance status', 'summary': [[WORDS[key], f'{count[key]} of {len(table)} faces', ''] for key in reversed(COLOURS)], 'rows': table,
            'columns': ['body', 'face', 'state', 'by', 'area_m2'], 'overlay': {'meshes': meshes, 'legend': legend},
            'notes': [*said, *([f'{", ".join(sorted(unmatched))}: no face could be matched with this size'] if unmatched else [])]}
