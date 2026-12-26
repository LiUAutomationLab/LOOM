"""The welds of a model as a list: what each weld joins, its number, and beads that close a loop as one weld (audit TR-040 and TR-033, 2026-12-13).

A bead touches the parts it joins, so their names are read from the model. Equal welds between the same parts are one line with one number: the weld table, the
table of a drawing and the symbol show the same number. Beads of one size that join the same parts and meet end to end until they come back to the first are one
weld all round, as a welder makes it: one line with their total length and the all-round mark. The beads stay bodies of their own in the model.
"""
from __future__ import annotations

REACH = 5e-5      # metres: a bead this near a part touches it


def _shapes_of(meshes):
    from mtstudio.kernel.geometry_kernel import shape_of
    found = {}
    for index, mesh in enumerate(meshes):
        if (mesh.get('properties') or {}).get('Weld size') or mesh.get('kind') == 'closed solid' or (mesh.get('properties') or {}).get('Stock'):
            try:
                found[index] = shape_of(mesh)
            except (ValueError, KeyError, TypeError):
                continue      # a body known by its properties only: listed without the parts it joins
    return found


def _touch(meshes, shapes, i, j):
    from mtstudio.kernel.true_distance import distance as true_distance
    a, b = meshes[i].get('bounds'), meshes[j].get('bounds')
    if i not in shapes or j not in shapes or (a and b and any(a[k] - REACH > b[k + 3] or b[k] - REACH > a[k + 3] for k in range(3))):
        return False
    measure = true_distance(shapes[i], shapes[j])
    return measure.IsDone() and measure.Value() <= REACH


def _closed_seam(mesh):
    """Whether the bead's seam (weld_seam, kept by the weld that laid it) comes back to its start."""
    import math
    runs = mesh.get('weld_seam') or []
    return len(runs) == 1 and len(runs[0]) > 2 and math.dist(runs[0][0], runs[0][-1]) < 1e-5


def _closed_bead(shape):
    """Whether one bead runs round and back to its start: its two end faces are the same place, or it has none."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_surface_quality import faces
    from OCP.BRepGProp import BRepGProp
    import math
    all_faces = list(faces(shape))
    counts = []
    for kind in (TopAbs_VERTEX, TopAbs_EDGE):
        walk, seen = TopExp_Explorer(shape, kind), []
        while walk.More():
            if not any(walk.Current().IsSame(other) for other in seen):
                seen.append(walk.Current())
            walk.Next()
        counts.append(len(seen))
    if counts[0] - counts[1] + len(all_faces) == 0:      # a ring: no ends at all
        return True
    flat = []
    for face in all_faces:
        if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
            measure = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, measure)
            centre = measure.CentreOfMass()
            flat.append(((centre.X(), centre.Y(), centre.Z()), measure.Mass()))
    return any(math.dist(a[0], b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-9 for k, a in enumerate(flat) for b in flat[k + 1:])


def _under(mesh, shape, shapes, parts):
    """(the parts a spot weld or clinch point goes through, (its place on the sheet, the way into the sheets))."""
    from mtstudio.kernel.true_distance import distance as true_distance
    from mtstudio.kernel.geometry_spot_welds import reach_of
    best = ((), None)
    for reach, centre, way in reach_of(shape, mesh['properties']):
        hit = tuple(part for part in parts if true_distance(reach, shapes[part]).Value() <= REACH)
        if len(hit) > len(best[0]):
            best = hit, (centre, way)
    return best


def _kind(properties):
    return tuple(str(properties.get(key) or '') for key in ('Weld size', 'Process', 'Weld type', 'Weld contour', 'Weld finish', 'Weld side', 'Field weld'))


def _loops(meshes, shapes, beads, joined):
    """[beads of one weld], each weld that is made of several beads end to end and back to the first as one entry."""
    alike, out, used = {}, [], set()
    for index in beads:
        properties = meshes[index]['properties']
        if joined[index] and not properties.get('Weld type') and not properties.get('Weld runs'):
            alike.setdefault((_kind(properties), joined[index], meshes[index].get('material', '')), []).append(index)
    for group in alike.values():
        if len(group) < 3:
            continue
        next_to = {i: {j for j in group if j != i and _touch(meshes, shapes, i, j)} for i in group}
        for start in group:
            if start in used:
                continue
            ring, todo = {start}, [start]
            while todo:
                for other in next_to[todo.pop()] - ring:
                    ring.add(other)
                    todo.append(other)
            if len(ring) >= 3 and all(len(next_to[i]) == 2 for i in ring):
                used |= ring
                out.append(sorted(ring))
    return sorted([*out, *([i] for i in beads if i not in used)])


def welds_of(meshes):
    """[{number, beads, joins, size, length (text), process, type, material, all_round, mass, known}], one for each weld, in the order of their numbers."""
    from mtstudio.kernel.geometry_bond_layer import filler_mass
    from mtstudio.kernel.geometry_frame import _bead_runs
    beads = [index for index, mesh in enumerate(meshes) if 'Weld size' in (mesh.get('properties') or {})]
    if not beads:
        return []
    shapes = _shapes_of(meshes)
    parts = [index for index in shapes if index not in set(beads)]
    joined = {bead: tuple(part for part in parts if _touch(meshes, shapes, bead, part)) for bead in beads}
    places = {}
    for bead in beads:
        if meshes[bead]['properties'].get('Weld type') in ('spot', 'clinch') and bead in shapes:      # a thin mark on one sheet: what lies under it is joined too
            joined[bead], places[bead] = _under(meshes[bead], shapes[bead], shapes, parts)
    name = lambda index: str(meshes[index].get('label') or meshes[index].get('output_port') or f'part {index + 1}')
    rows = []
    for ring in _loops(meshes, shapes, beads, joined):
        first = meshes[ring[0]]
        properties = first['properties']
        runs = _bead_runs(properties) if properties.get('Weld runs') else None      # a split bead is one solid of several runs: each run is its own line
        said = str(properties.get('All around') or '').strip().lower() in ('yes', 'true', 'on', '1')
        round_ = said or len(ring) > 1 or (not properties.get('Weld type') and not runs and (_closed_seam(first) or ring[0] in shapes and _closed_bead(shapes[ring[0]])))
        total = sum(sum(_bead_runs(meshes[index]['properties'])) for index in ring)
        weighed = [filler_mass(meshes[index]['properties'], meshes[index]['density']) if meshes[index]['properties'].get('Weld look') == 'simple' else meshes[index]['volume'] * meshes[index]['density']
                   for index in ring if meshes[index].get('density') and meshes[index].get('volume')]
        for run in runs or [None]:
            length = f'{run:.1f} mm' if run is not None else f'{total:.1f} mm' if len(ring) > 1 else str(properties.get('Weld length') or '')
            rows.append({'beads': ring, 'joins': ' + '.join(dict.fromkeys(name(part) for part in joined[ring[0]])), 'size': str(properties['Weld size']), 'length': length,
                         'process': str(properties.get('Process') or ''), 'type': str(properties.get('Weld type') or ''), 'material': first.get('material') or '', 'all_round': round_,
                         'place': places.get(ring[0]), 'mass': sum(weighed) * (1.0 if run is None else run / (sum(runs) or 1.0)), 'known': len(weighed) == len(ring), 'properties': properties})
    keys = sorted({line_key(row) for row in rows})
    for row in rows:
        row['number'] = keys.index(line_key(row)) + 1
    return sorted(rows, key=lambda row: row['number'])


def line_key(row):
    """Two welds with one key are one line of the table: the same weld between the same parts."""
    return row['size'], row['length'], row['process'], row['type'], row['material'], row['joins'], row['all_round'], *_kind(row['properties'])[3:]


def weld_table(meshes):
    """CSV: the welds of the model by number, with the parts each joins, its size, length and process, how many there are, total run and mass."""
    import csv
    import io
    rows = {}
    for weld in welds_of(meshes):
        rows.setdefault(weld['number'], []).append(weld)
    if not rows:
        raise ValueError('The model has no weld beads: add some with Weldments > Weld bead')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['item', 'weld_size_mm', 'length_mm', 'process', 'material', 'quantity', 'total_run_mm', 'total_mass_kg', 'all_round', 'joins'])
    count, total_run, total_mass = 0, 0.0, 0.0
    for number, welds in rows.items():
        first, mass = welds[0], sum(weld['mass'] for weld in welds)
        value = float(first['length'].split()[0]) if first['length'] else 0.0
        count, total_run, total_mass = count + len(welds), total_run + value * len(welds), total_mass + mass
        writer.writerow([number, first['size'].split()[0], f'{value:g}', f"{first['process']} ({first['type']})" if first['type'] else first['process'], first['material'], len(welds),
                         f'{value * len(welds):g}', f'{mass:.4g}' if all(weld['known'] for weld in welds) else '', 'yes' if first['all_round'] else '', first['joins']])
    writer.writerow(['TOTAL', '', '', '', '', count, f'{total_run:g}', f'{total_mass:.4g}' if total_mass else ''])
    return out.getvalue().encode('utf-8')
