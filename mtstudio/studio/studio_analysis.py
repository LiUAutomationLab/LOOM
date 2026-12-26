"""Inspect analyses for the open model, as JSON for the Analysis panel and the 3D view (GET /api/library/analysis).

`run_analysis(root, path, kind, options)` evaluates the model (the cached workspace, as the exports do), rebuilds the exact shapes and runs one
analysis from the kernel modules (geometry_measure, geometry_surface_quality, geometry_part_colours, geometry_body_checks). The answer:

    {'kind', 'title', 'summary': [[label, value, unit], ...], 'rows': [...], 'columns': [...], 'overlay': {...}, 'warnings', 'skipped'}

`overlay` is what ui/src/analysisOverlays.js draws over the part, all in model metres:
    meshes:  [{'body', 'positions', 'normals', 'indices', 'values'}]   coloured by `legend`, or drawn with `shader` ('zebra', 'environment')
    lines:   [{'points': [[x, y, z], ...], 'color'}]                   outlines, combs, isocurves, continuity edges, a measured distance
    markers: [{'at', 'label', 'color'}]                                 centres of mass, measured points
    legend:  see geometry_part_colours
Values are rounded (positions to 0.1 micrometre) to keep the answer small; the numbers in summary and rows are not.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

KINDS = ('checklist', 'review-notes', 'properties', 'measure', 'section', 'mass', 'draft', 'thickness', 'accessibility', 'components', 'curvature', 'min-radius', 'zebra', 'environment',
         'isocurves', 'comb', 'control-points', 'continuity', 'contact', 'compare', 'self-intersection', 'proximity', 'geometry', 'repair', 'design', 'dependents', 'versions', 'bodies',
         'sheet-check', 'sheet-flat', 'interference', 'near-clash', 'hole-alignment', 'by-value', 'print-check', 'symmetry', 'stack', 'watched', 'quality', 'tolerance-status', 'size-scheme', 'fitting')
SOURCE_ONLY = ('design', 'dependents', 'versions')


def _round(values, digits=7):
    return [None if v is None else (round(v, digits) if math.isfinite(v) else None) for v in values]


def _overlay_mesh(body, mesh, values=True):
    return {'body': body, 'positions': _round(mesh['positions']), 'normals': _round(mesh['normals'], 5), 'indices': mesh['indices'],
            **({'values': _round(mesh['values'], 9)} if values and mesh.get('values') else {})}


def _float(value, default):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _vector(value, default):
    try:
        vector = [float(c) for c in value]
    except (TypeError, ValueError):
        return list(default)
    if len(vector) != 3 or not any(vector) or not all(map(math.isfinite, vector)):
        return list(default)
    return vector


def _label(mesh, index):
    return str(mesh.get('label') or mesh.get('id') or f'body {index + 1}')


def _bodies(meshes, wanted):
    """[(id, label, mesh, shape)] of the model's solids, only those named in `wanted` (ids or labels) when it is given."""
    from mtstudio.kernel.geometry_export import _shapes
    pairs, skipped = _shapes(meshes)
    rows = [(str(mesh.get('id') or _label(mesh, i)), _label(mesh, i), mesh, shape) for i, (mesh, shape) in enumerate(pairs)]
    if wanted:
        wanted = {str(name) for name in wanted}
        rows = [row for row in rows if row[0] in wanted or row[1] in wanted]
        if not rows:
            raise ValueError('None of the chosen bodies is in the model')
    if not rows:
        raise ValueError('Nothing to analyse: the model produced no solids with an exact shape')
    return rows, skipped


def _compound_of(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for shape in shapes:
        builder.Add(compound, shape)
    return compound


def _picks(options):
    return [pick for pick in (options.get('picks') or []) if isinstance(pick, dict) and pick.get('point') is not None][:50]


def _picked(bodies, everything, options, what):
    """The analysis' bodies, or when `picks` ([{body, point, kind}]) are given only the faces (what='face') or edges (what='edge') picked:
    [(id, label, mesh, compound of the picked pieces)], one row per body picked. A face picked for an edge analysis gives all its edges."""
    picks = _picks(options)
    if not picks:
        return bodies
    from mtstudio.kernel.geometry_surface_quality import unique_edges
    found = {}
    for pick in picks:
        row = _pick_row(everything, pick)
        point = [float(c) for c in pick['point']]
        kind = what
        if what == 'edge' and pick.get('kind') == 'face':
            pieces = unique_edges(_nearest_sub(row[3], point, 'face'))
        else:
            pieces = [_nearest_sub(row[3], point, kind)]
        entry = found.setdefault(row[0], (row, []))
        entry[1].extend(piece for piece in pieces if not any(piece.IsSame(other) for other in entry[1]))
    return [(row[0], row[1], row[2], _compound_of(pieces)) for row, pieces in found.values()]


def _merged_legend(legends):
    """One legend for several bodies: ranges are widened to cover them all; bands and classes are the same for every body."""
    first = dict(legends[0])
    if first.get('type') == 'range':
        first['min'] = min(legend['min'] for legend in legends)
        first['max'] = max(legend['max'] for legend in legends)
    return first


def _mm(value):
    return None if value is None else value * 1000


# ---------------------------------------------------------------- one function per analysis
def _measure(bodies, options):
    from mtstudio.kernel.geometry_measure import MAX_PICKS, measure
    by_id = {row[0]: row for row in bodies}
    by_id.update({row[1]: row for row in bodies})
    picks = []
    for pick in (options.get('picks') or [])[:MAX_PICKS]:   # audit PF-061: up to 16 picks (was two)
        row = by_id.get(str(pick.get('body')))
        if row is None:
            raise ValueError(f"Body {pick.get('body')} is not in the model")
        point = _vector(pick.get('point'), (0, 0, 0)) if pick.get('point') is not None else None
        picks.append((row[3], point, pick.get('kind') or 'auto', _float(pick.get('snap'), None) if pick.get('snap') is not None else None))
    if not picks:
        raise ValueError('Pick a face, edge, vertex or body to measure')
    mode = str(options.get('mode') or 'min')
    project = str(options.get('project') or '') or None
    report = measure(picks, mode=mode, project=project)
    summary, lines, markers = [], [], []
    for number, item in enumerate(report['items'], 1):
        name = f"{number}: {item['kind']}" + (f" ({item['type']})" if item.get('type') else '')
        summary.append([f'Pick {name}', '', ''])
        for key, unit in (('length_m', 'm'), ('area_m2', 'm2'), ('volume_m3', 'm3'), ('radius_m', 'm'), ('diameter_m', 'm'), ('major_radius_m', 'm'),
                          ('minor_radius_m', 'm'), ('half_angle_deg', 'deg')):
            if key in item:
                summary.append([key.rsplit('_', 1)[0].replace('_', ' ').capitalize(), item[key], unit])
        for key in ('point_m', 'centre_m'):
            if key in item:
                markers.append({'at': item[key], 'label': str(number), 'color': '#e0533d'})
                summary.append(['Point' if key == 'point_m' else 'Centre', item[key], 'point'])
                break
        if 'normal' in item:
            summary.append(['Normal', item['normal'], 'direction'])
        if 'axis' in item:
            summary.append(['Axis', item['axis'], 'direction'])
        if item.get('kind') == 'edge':
            lines.append({'points': [item['start_m'], item['end_m']] if item.get('type') == 'line' else [item['start_m'], item['end_m']], 'color': '#e0533d'})
    between = report.get('between') or {}
    if between:
        for key, label, unit in (('distance_m', 'Shortest distance', 'm'), ('plane_gap_m', 'Distance between the planes', 'm'),
                                 ('axis_gap_m', 'Distance between the axes', 'm'), ('centre_distance_m', 'Distance between the centres', 'm'),
                                 ('angle_deg', 'Angle', 'deg'),
                                 ('other_angle_deg', 'Angle the other way', 'deg')):
            if key in between:
                summary.append([label, between[key], unit])
        if 'delta_m' in between:
            summary.append(['dX, dY, dZ', between['delta_m'], 'vector'])
        if 'mode_distance_m' in between:   # PF-061: centre to centre, or the largest distance; and seen on a plane
            summary.append([{'centre': 'Centre distance', 'max': 'Largest distance'}.get(between['mode'], 'Shortest distance'), between['mode_distance_m'], 'm'])
        if 'projected_m' in between:
            summary.append([f"Distance seen on {between['projection'].upper()}", between['projected_m'], 'm'])
        shown = between.get('mode_points_m') if between.get('mode') in ('centre', 'max') else between.get('points_m')
        if shown:
            lines.append({'points': shown, 'color': '#e0533d', 'width': 2})
            markers.extend({'at': p, 'label': '', 'color': '#e0533d'} for p in shown)
    for pair in report.get('pairs') or []:
        summary.append([f"Pick {pair['from']} to {pair['to']}", pair.get('projected_m', pair['distance_m']), 'm'])
    for key, label, unit in (('length_m', 'Total length', 'm'), ('area_m2', 'Total area', 'm2'), ('volume_m3', 'Total volume', 'm3')):
        if key in (report.get('totals') or {}):
            summary.append([label, report['totals'][key], unit])
    return {'title': 'Measure', 'summary': summary, 'report': report, 'overlay': {'lines': lines, 'markers': markers}}


NAMED_PLANES = {'xy': [0.0, 0.0, 1.0], 'yz': [1.0, 0.0, 0.0], 'xz': [0.0, 1.0, 0.0], 'zx': [0.0, 1.0, 0.0]}


def _pick_row(bodies, pick):
    for row in bodies:
        if str(pick.get('body')) in (row[0], row[1]):
            return row
    raise ValueError(f"Body {pick.get('body')} is not in the model")


def _nearest_sub(shape, point, what):
    """The face or edge of `shape` nearest `point` (model metres)."""
    from mtstudio.kernel.geometry_surface_quality import faces, unique_edges
    from mtstudio.kernel.geometry_surface_recipes import nearest
    found = faces(shape) if what == 'face' else unique_edges(shape)
    if not found:
        raise ValueError(f'The picked body has no {what}')
    return nearest(found, list(point))


def _face_plane(shape, point):
    """(origin, normal) of the plane of the face nearest `point`: the face's own plane when it is flat, else the plane touching it there."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_surface_recipes import face_normal
    face = _nearest_sub(shape, point, 'face')
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() == GeomAbs_Plane:
        plane = surface.Plane()
        o, d = plane.Location(), plane.Axis().Direction()
        normal = [d.X(), d.Y(), d.Z()]
        if face.Orientation() == TopAbs_REVERSED:
            normal = [-c for c in normal]
        n = normal
        offset = sum((p - c) * k for p, c, k in zip(point, (o.X(), o.Y(), o.Z()), n))      # the picked point dropped onto the plane
        return [p - offset * k for p, k in zip(point, n)], normal
    from mtstudio.kernel.geometry_construct import surface_point
    at, normal = surface_point(face, list(point))
    return list(at), list(normal)


def section_planes(bodies, options):
    """The planes to cut: [(origin, normal)]. The first is the picked face's plane (`face`: {body, point}), a named plane of the model (`plane`:
    XY, YZ or XZ, through the origin or `origin`), or `origin` / `normal` (unset origin: the middle of the bodies). `offset` moves it along its
    normal, `flip` turns the normal round (the view keeps the other side). `sections` adds more planes ({origin, normal} each), cut at once."""
    normal = _vector(options.get('normal'), (0, 0, 1))
    named = str(options.get('plane') or '').strip().lower()
    face = options.get('face')
    if isinstance(face, dict) and face.get('point') is not None:
        origin, normal = _face_plane(_pick_row(bodies, face)[3], _vector(face.get('point'), (0, 0, 0)) if any(face['point']) else [0.0, 0.0, 0.0])
    elif named:
        if named not in NAMED_PLANES:
            raise ValueError('plane must be XY, YZ or XZ')
        normal = list(NAMED_PLANES[named])
        origin = [float(c) for c in options['origin']] if isinstance(options.get('origin'), (list, tuple)) and len(options['origin']) == 3 else [0.0, 0.0, 0.0]
    elif options.get('origin') is not None:
        origin = _vector(options.get('origin'), (0, 0, 0)) if any(options['origin']) else [0.0, 0.0, 0.0]
    else:     # through the middle of the bodies' box
        from mtstudio.kernel.geometry_analysis import _box_of
        boxes = [_box_of(shape) for *_, shape in bodies]
        origin = [(min(b[i] for b in boxes) + max(b[i + 3] for b in boxes)) / 2 for i in range(3)]
    size = math.sqrt(sum(c * c for c in normal))
    normal = [c / size for c in normal]
    offset = _float(options.get('offset'), 0.0)
    origin = [o + offset * n for o, n in zip(origin, normal)]
    if options.get('flip'):
        normal = [-c for c in normal]
    planes = [(origin, normal)]
    for extra in (options.get('sections') or [])[:12]:
        if isinstance(extra, dict):
            n = _vector(extra.get('normal'), normal)
            planes.append((_vector(extra.get('origin'), (0, 0, 0)) if extra.get('origin') is not None and any(extra['origin']) else [0.0, 0.0, 0.0], n))
    return planes


def _hatch(face, origin, normal, spacing, limit=400):
    """Hatch lines across a cut face at 45 degrees to the plane's own axes, `spacing` apart: [[start, end], ...]."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    from OCP.TopAbs import TopAbs_VERTEX, TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRep import BRep_Tool
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.occ_compat import bbox_limits, occ_vertex
    n = normal
    helper = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = [helper[1] * n[2] - helper[2] * n[1], helper[2] * n[0] - helper[0] * n[2], helper[0] * n[1] - helper[1] * n[0]]
    length = math.sqrt(sum(c * c for c in u))
    u = [c / length for c in u]
    v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
    across = [(a - b) / math.sqrt(2) for a, b in zip(u, v)]      # the hatch runs along (u + v), so the cutting planes stand square to it
    box = Bnd_Box()
    BRepBndLib.Add_s(face, box)
    limits = bbox_limits(box)
    corners = [[limits[0 + 3 * (i & 1)], limits[1 + 3 * ((i >> 1) & 1)], limits[2 + 3 * ((i >> 2) & 1)]] for i in range(8)]
    reach = [sum((c - o) * a for c, o, a in zip(corner, origin, across)) for corner in corners]
    low, high = min(reach), max(reach)
    count = int((high - low) / spacing)
    if count > limit:
        spacing = (high - low) / limit
        count = limit
    lines = []
    for k in range(1, count + 1):
        at = low + k * spacing
        cut = BRepAlgoAPI_Section(face, gp_Pln(gp_Pnt(*[o + at * a for o, a in zip(origin, across)]), gp_Dir(*across)), True)
        if not cut.IsDone():
            continue
        edges = TopExp_Explorer(cut.Shape(), TopAbs_EDGE)
        while edges.More():
            ends, vertices = [], TopExp_Explorer(edges.Current(), TopAbs_VERTEX)
            while vertices.More():
                p = BRep_Tool.Pnt_s(occ_vertex(vertices.Current()))
                ends.append([p.X(), p.Y(), p.Z()])
                vertices.Next()
            if len(ends) >= 2:
                lines.append([ends[0], ends[-1]])
            edges.Next()
    return lines


def _section(bodies, options):
    from mtstudio.kernel.geometry_measure import section
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh
    planes = section_planes(bodies, options)
    hatch = _float(options.get('hatch'), 0.0)
    rows, lines, meshes, total_area, total_length, faces, outline = [], [], [], 0.0, 0.0, [], []
    for number, (origin, normal) in enumerate(planes, 1):
        for body, label, _, shape in bodies:
            cut = section(shape, origin, normal)
            total_area += cut['area_m2']
            total_length += cut['perimeter_m']
            if cut['area_m2'] or cut['lines']:
                rows.append({**({'section': number} if len(planes) > 1 else {}), 'body': label, 'area_m2': cut['area_m2'],
                             'perimeter_m': cut['perimeter_m'], 'centroid_m': cut['centroid_m']})
            lines.extend({'points': points, 'color': '#d9453b', 'width': 2} for points in cut['lines'])
            if number == 1 and cut['face'] is not None:
                faces.append(cut['face'])
                outline.extend(point for points in cut['lines'] for point in points)
            if cut['face'] is not None:
                meshes.append(_overlay_mesh(body if len(planes) == 1 else f'{body}#{number}', analysis_mesh(cut['face'], lambda node: 0, angular=0.3)))
                if hatch > 0:
                    lines.extend({'points': segment, 'color': '#7a2b22', 'width': 1} for segment in _hatch(cut['face'], origin, normal, hatch))
    origin, normal = planes[0]
    summary = [['Plane origin', origin, 'point'], ['Plane normal', normal, 'direction'], ['Cut area', total_area, 'm2'], ['Outline length', total_length, 'm'],
               ['Bodies cut', len({row['body'] for row in rows}), '']]
    if len(planes) > 1:
        summary.append(['Sections', len(planes), ''])
    if hatch > 0:
        summary.append(['Hatch spacing', hatch, 'm'])
    if faces:      # the beam numbers of the first cut; several parts cut together are taken as one section of one material
        from mtstudio.kernel.geometry_section_properties import section_properties
        found = section_properties(faces, normal, outline)
        first, second = found['axis_names']
        summary += [['Centroid', found['centroid_m'], 'point'],
                    [f'Second moment about {first}', found['second_moment_m4'][0] * 1e12, 'mm4'], [f'Second moment about {second}', found['second_moment_m4'][1] * 1e12, 'mm4'],
                    [f'Section modulus about {first}', found['section_modulus_m3'][0], 'm3'], [f'Section modulus about {second}', found['section_modulus_m3'][1], 'm3'],
                    ['Largest and smallest second moment', [value * 1e12 for value in found['principal_m4']], 'mm4'], ['Polar moment', sum(found['second_moment_m4']) * 1e12, 'mm4']]
        reach = max(math.dist(found['centroid_m'], point) for point in outline) * 1.15
        for axis, tone in zip(found['principal_axes'], ('#2f6fd6', '#3aa05a')):
            lines.append({'points': [[c - a * reach for c, a in zip(found['centroid_m'], axis)], [c + a * reach for c, a in zip(found['centroid_m'], axis)]], 'color': tone, 'width': 2})
    return {'title': 'Section', 'summary': summary, 'columns': (['section'] if len(planes) > 1 else []) + ['body', 'area_m2', 'perimeter_m', 'centroid_m'],
            'rows': rows, 'overlay': {'meshes': meshes, 'lines': lines, 'legend': {'type': 'classes', 'classes': [{'label': 'Cut face', 'color': '#f08a5d'}] + ([{'label': 'Stiffest about this axis', 'color': '#2f6fd6'}, {'label': 'Weakest about this axis', 'color': '#3aa05a'}] if faces else [])},
                                      'section': {'origin': origin, 'normal': normal}}}


def component_of(mesh, depth=1):
    """The component a body belongs to: the first `depth` modules of its instance path (the top-level module of the model, then its child
    modules), with list items ([0]) dropped; the output it came out of when it has no path."""
    path = str(mesh.get('instance_path') or '')
    if not path:
        from mtstudio.kernel.mesh_origin import ITEM, chain_of, last_name, top_link
        link = top_link(mesh)
        if link is not None:      # the part or sub-assembly put in, whatever output its bodies come out of (AS-154)
            inner = str(chain_of(mesh)[0].get('instance_path') or '').split('.')[1:]
            name = last_name(link['instance_path'])
            return '.'.join(ITEM.sub('', part) for part in inner[:depth]) if depth > 1 and inner and ITEM.sub('', inner[0]) == name else name
        return str(mesh.get('output_port') or mesh.get('label') or 'body').split('[')[0]
    return '.'.join(re.sub(r'\[\d+\]$', '', part) for part in path.split('.')[:depth])


def _mass(bodies, options):
    from mtstudio.kernel.geometry_body_checks import mass_properties_full
    given, bodies = len(bodies), [row for row in bodies if not row[2].get('reference_only')]      # a neighbour or a space model has no mass here (AS-016)
    if not bodies:
        raise ValueError('These parts are for reference only, so they are not weighed')
    report = mass_properties_full([(label, shape, mesh.get('density')) for _, label, mesh, shape in bodies])
    whole = report['assembly']
    rows = [{key: row[key] for key in ('label', 'basis', 'mass_kg', 'volume_m3', 'area_m2', 'centre_of_mass_m', 'principal_moments', 'radii_of_gyration_m', 'relative_error')}
            for row in report['bodies']]
    markers = [{'at': row['centre_of_mass_m'], 'label': row['label'], 'color': '#2f7fbf'} for row in report['bodies']] if len(bodies) > 1 else []
    markers.append({'at': whole['centre_of_mass_m'], 'label': 'Centre of mass' if whole['mass_kg'] is not None else 'Centre of volume', 'color': '#e0533d', 'size': 2})
    from mtstudio.kernel.geometry_surface_quality import size_of
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    everything, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(everything)
    for *_, shape in bodies:
        builder.Add(everything, shape)
    reach = size_of(everything) * 0.35
    colours = ('#d9453b', '#3aa05a', '#2f7fbf')
    lines = [{'points': [[c - a * reach for c, a in zip(whole['centre_of_mass_m'], axis)], [c + a * reach for c, a in zip(whole['centre_of_mass_m'], axis)]],
              'color': colours[i], 'width': 2} for i, axis in enumerate(whole['principal_axes'])]
    summary = [['Basis', whole['basis'], ''], ['Mass', whole['mass_kg'], 'kg'], ['Volume', whole['volume_m3'], 'm3'], ['Surface area', whole['area_m2'], 'm2'],
               ['Centre of mass', whole['centre_of_mass_m'], 'point']]
    if given > len(bodies):
        summary.append(['Reference bodies, not weighed', given - len(bodies), ''])
    unit = 'kg m2' if whole['mass_kg'] is not None else 'm5'
    for i, (moment, axis, radius) in enumerate(zip(whole['principal_moments'], whole['principal_axes'], whole['radii_of_gyration_m']), 1):
        summary.append([f'Principal moment {i}', moment, unit])
        summary.append([f'Principal axis {i}', axis, 'direction'])
        summary.append([f'Radius of gyration {i}', radius, 'm'])
    about = options.get('about')
    if isinstance(about, (list, tuple)) and len(about) == 3:      # the inertia about a chosen point too (parallel axes)
        about = [float(c) for c in about]
        weight = whole['mass_kg'] if whole['mass_kg'] is not None else whole['volume_m3']
        d = [c - p for c, p in zip(whole['centre_of_mass_m'], about)]
        square = sum(x * x for x in d)
        shifted = [[whole['inertia_kg_m2'][r][c] + weight * ((square if r == c else 0.0) - d[r] * d[c]) for c in range(3)] for r in range(3)]
        summary += [['Inertia about', about, 'point']] + [[f'I{"xyz"[r]}{"xyz"[c]} about the point', shifted[r][c], unit] for r in range(3) for c in range(r, 3)]
        markers.append({'at': about, 'label': 'Reference point', 'color': '#3aa05a'})
    per = str(options.get('per') or 'body').strip().lower()
    if per not in ('body', 'component', 'subcomponent'):
        raise ValueError('per must be body, component or subcomponent')
    if per != 'body':      # one row per component: everything a top-level module makes, its child modules' bodies included (component), or each child on its own row (subcomponent)
        groups = {}
        for body in bodies:
            groups.setdefault(component_of(body[2], 1 if per == 'component' else 2), []).append(body)
        rows = []
        for name, members in groups.items():
            group = mass_properties_full([(label, shape, mesh.get('density')) for _, label, mesh, shape in members])['assembly']
            rows.append({'label': name, 'bodies': len(members), **{key: group[key] for key in ('basis', 'mass_kg', 'volume_m3', 'area_m2', 'centre_of_mass_m', 'principal_moments', 'radii_of_gyration_m')}})
        summary.append(['Rows per', per, ''])
    return {'title': 'Mass properties', 'summary': summary, 'matrix': whole['inertia_kg_m2'], 'matrix_unit': unit,
            'columns': ['label', 'basis', 'mass_kg', 'volume_m3', 'area_m2', 'centre_of_mass_m', 'principal_moments', 'radii_of_gyration_m', 'relative_error'] if per == 'body'
            else ['label', 'bodies', 'basis', 'mass_kg', 'volume_m3', 'area_m2', 'centre_of_mass_m', 'principal_moments', 'radii_of_gyration_m'],
            'rows': rows, 'report': {'bodies': report['bodies'], 'assembly': whole}, 'overlay': {'markers': markers, 'lines': lines}}


def _per_body(bodies, compute, title, summarise):
    meshes, legends, results = [], [], []
    for body, label, _, shape in bodies:
        result = compute(shape, body, label)
        meshes.append(_overlay_mesh(body, result['mesh']))
        legends.append(result['legend'])
        results.append((label, result))
    summary, rows, columns = summarise(results)
    return {'title': title, 'summary': summary, 'rows': rows, 'columns': columns, 'overlay': {'meshes': meshes, 'legend': _merged_legend(legends)}}


def _draft(bodies, options):
    from mtstudio.kernel.geometry_part_colours import draft_analysis
    pull, minimum = _vector(options.get('pull'), (0, 0, 1)), max(_float(options.get('minimum_deg'), 1.0), 0.01)

    def summarise(results):
        area = {}
        rows = []
        for label, result in results:
            for key, value in result['area_by_class_m2'].items():
                area[key] = area.get(key, 0.0) + value
            rows.extend({'body': label, **row} for row in result['faces'] if row['class'] != 'positive' or options.get('all_faces'))
        return ([['Pull direction', pull, 'direction'], ['Minimum draft', minimum, 'deg'], ['Area with positive draft', area.get('positive', 0), 'm2'],
                 ['Area with negative draft', area.get('negative', 0), 'm2'], ['Area with too little draft', area.get('little', 0), 'm2'],
                 ['Area with no draft', area.get('straight', 0), 'm2']], rows, ['body', 'face', 'class', 'min_deg', 'max_deg', 'area_m2'])
    return _per_body(bodies, lambda shape, *_: draft_analysis(shape, pull, minimum), 'Draft analysis', summarise)


def _thickness(bodies, options):
    from mtstudio.kernel.geometry_part_colours import thickness_analysis
    minimum = _float(options.get('minimum'), 0.0) or None

    def summarise(results):
        rows = [{'body': label, 'min_thickness_m': r['min_thickness_m'], 'max_thickness_m': r['max_thickness_m'], 'at_m': r['at_m'],
                 **({'points_under_minimum': r['under_minimum']} if minimum else {})} for label, r in results]
        thinnest = min((r['min_thickness_m'] for _, r in results if r['min_thickness_m'] is not None), default=None)
        unmeasured = [label for label, r in results if r['min_thickness_m'] is None]      # audit REV-011: a body too small to sample is named, not dropped
        return ([['Thinnest wall', thinnest, 'm']] + ([['Minimum wall', minimum, 'm']] if minimum else [])
                + ([['Not measured (too small to sample)', ', '.join(unmeasured[:6]) + (f' and {len(unmeasured) - 6} more' if len(unmeasured) > 6 else ''), '']] if unmeasured else [])), rows, list(rows[0].keys()) if rows else []
    return _per_body(bodies, lambda shape, *_: thickness_analysis(shape, minimum), 'Wall thickness', summarise)


def _accessibility(bodies, options, everything):
    from mtstudio.kernel.geometry_part_colours import accessibility
    directions = [_vector(d, (0, 0, 1)) for d in (options.get('directions') or [[0, 0, 1]])][:6]

    def compute(shape, body, label):
        others = [other for other_body, _, _, other in everything if other_body != body]
        return accessibility(shape, directions, others=others)

    def summarise(results):
        rows = [{'body': label, 'reached_m2': r['area_reached_m2'], 'blocked_m2': r['area_blocked_m2'], 'faces_away_m2': r['area_away_m2'],
                 **{f'from {i + 1}': a for i, a in enumerate(r['area_by_direction_m2'])}} for label, r in results]
        return ([['Tool directions', len(directions), ''], ['Area reached', sum(r['area_reached_m2'] for _, r in results), 'm2'],
                 ['Area blocked', sum(r['area_blocked_m2'] for _, r in results), 'm2']], rows, list(rows[0].keys()) if rows else [])
    return _per_body(bodies, compute, 'Accessibility', summarise)


def _components(bodies, options):
    from mtstudio.kernel.geometry_part_colours import component_colours
    report = component_colours([(label, shape) for _, label, _, shape in bodies])
    meshes = [_overlay_mesh(body, row['mesh']) for (body, *_), row in zip(bodies, report['bodies'])]
    return {'title': 'Component colours', 'summary': [['Components', len(bodies), '']], 'rows': [{'body': row['label'], 'color': row['color']} for row in report['bodies']],
            'columns': ['body', 'color'], 'overlay': {'meshes': meshes, 'legend': report['legend']}}


def _curvature(bodies, options):
    from mtstudio.kernel.geometry_surface_quality import curvature_map
    kind = options.get('type') or 'gaussian'

    def summarise(results):
        rows = [{'body': label, 'min': r['min'], 'max': r['max']} for label, r in results]
        unit = results[0][1]['legend']['unit']
        return [['Curvature', kind, ''], ['Smallest', min(r['min'] for _, r in results), unit], ['Largest', max(r['max'] for _, r in results), unit]], rows, ['body', 'min', 'max']
    return _per_body(bodies, lambda shape, *_: curvature_map(shape, kind), 'Curvature map', summarise)


def _min_radius(bodies, options, everything=None):
    from mtstudio.kernel.geometry_surface_quality import minimum_radius
    bodies = _picked(bodies, everything or bodies, options, 'face')
    limit = _float(options.get('limit'), 0.0) or None
    result = _per_body(bodies, lambda shape, *_: minimum_radius(shape, limit=limit), 'Minimum radius',
                       lambda results: ([['Smallest radius', min((r['min_radius_m'] for _, r in results if r['min_radius_m']), default=None), 'm']]
                                        + ([['Limit', limit, 'm'], ['Points under the limit', sum(r['under_limit'] for _, r in results), '']] if limit else []),
                                        [{'body': label, 'min_radius_m': r['min_radius_m'], 'concave': r['concave'], 'at_m': r['at_m']} for label, r in results],
                                        ['body', 'min_radius_m', 'concave', 'at_m']))
    result['overlay']['markers'] = [{'at': row['at_m'], 'label': 'R min', 'color': '#e0533d'} for row in result['rows'] if row['at_m']]
    return result


def _shaded(bodies, options, shader):
    from mtstudio.kernel.geometry_surface_quality import normals_mesh
    meshes = [_overlay_mesh(body, normals_mesh(shape)['mesh'], values=False) for body, _, _, shape in bodies]
    title = 'Zebra stripes' if shader == 'zebra' else 'Reflection map'
    return {'title': title, 'summary': [['Bodies', len(bodies), '']], 'overlay': {'meshes': meshes, 'shader': shader,
            'stripes': max(4, min(int(_float(options.get('stripes'), 12)), 60)), 'direction': _vector(options.get('direction'), (0, 0, 1))}}


def _control_points(bodies, options, everything=None):
    """The control points of the faces (picked faces, or every face): the net drawn on the part, and per face its kind, degree, points and spans (gap 15)."""
    from mtstudio.kernel.geometry_surface_quality import control_nets
    bodies = _picked(bodies, everything or bodies, options, 'face')
    lines, markers, rows, budget = [], [], [], 20000
    for _, label, _, shape in bodies:
        for row in control_nets(shape):
            rows.append({'body': label, 'face': row['face'], 'surface': row['kind'], 'degree': '' if row['degree'] is None else f'{row["degree"][0]} x {row["degree"][1]}',
                         'control_points': '' if row['poles'] is None else f'{row["poles"][0]} x {row["poles"][1]}', 'spans': '' if row['spans'] is None else f'{row["spans"][0]} x {row["spans"][1]}'})
            net = row['net']
            if not net or budget <= 0:
                continue
            lines.extend({'points': run, 'color': '#2f7fbf'} for run in net)
            lines.extend({'points': [run[j] for run in net], 'color': '#d9453b'} for j in range(len(net[0])))
            markers.extend({'at': point, 'color': '#202830', 'size': 0.45} for run in net for point in run)
            budget -= sum(len(run) for run in net)
    free = [row for row in rows if row['degree']]
    return {'title': 'Control points', 'summary': [['Faces', len(rows), ''], ['Faces with control points', len(free), ''],
                                                    ['Most control points on a face', max((int(row['control_points'].split(' x ')[0]) * int(row['control_points'].split(' x ')[1]) for row in free), default=0), '']],
            'rows': rows, 'columns': ['body', 'face', 'surface', 'degree', 'control_points', 'spans'],
            'overlay': {'lines': lines, 'markers': markers, 'legend': {'type': 'classes', 'classes': [{'label': 'Rows along u', 'color': '#2f7fbf'}, {'label': 'Rows along v', 'color': '#d9453b'}]}},
            **({'warnings': ['Drawn for the first faces only: the nets hold too many points to draw at once. Pick faces to see theirs.']} if budget <= 0 else {})}


def _isocurves(bodies, options, everything=None):
    from mtstudio.kernel.geometry_surface_quality import isocurves
    bodies = _picked(bodies, everything or bodies, options, 'face')
    count = max(1, min(int(_float(options.get('count'), 6)), 30))
    lines, rows = [], []
    for _, label, _, shape in bodies:
        report = isocurves(shape, count=count)
        lines.extend({'points': line['points'], 'color': '#2f7fbf' if line['fixed'] == 'u' else '#d9453b'} for line in report['lines'])
        rows.append({'body': label, 'lines': report['count']})
    return {'title': 'Isocurves', 'summary': [['Lines per direction and face', count, ''], ['Lines drawn', len(lines), '']], 'rows': rows, 'columns': ['body', 'lines'],
            'overlay': {'lines': lines, 'legend': {'type': 'classes', 'classes': [{'label': 'Constant u', 'color': '#2f7fbf'}, {'label': 'Constant v', 'color': '#d9453b'}]}}}


SECTION_NORMALS = {'XY': (0.0, 0.0, 1.0), 'YZ': (1.0, 0.0, 0.0), 'XZ': (0.0, 1.0, 0.0)}


def _comb(bodies, options, everything=None):
    """Combs on the bodies' curved edges (or the picked ones), or with `section` XY, YZ or XZ on the outline that plane cuts, `offset` metres from the origin (gap 15)."""
    from mtstudio.kernel.geometry_surface_quality import curvature_combs, smooth_section
    plane = str(options.get('section') or '').upper()
    if plane and plane not in SECTION_NORMALS:
        raise ValueError('section is XY, YZ or XZ')
    bodies = _picked(bodies, everything or bodies, options, 'edge') if not plane else bodies
    if plane:
        normal = SECTION_NORMALS[plane]
        origin = [c * _float(options.get('offset'), 0.0) for c in normal]
        bodies = [(key, label, mesh, smooth_section(shape, origin, normal)) for key, label, mesh, shape in bodies]
    scale = _float(options.get('scale'), 0.0) or None
    lines, rows = [], []
    for _, label, _, shape in bodies:
        report = curvature_combs(shape, samples=max(4, min(int(_float(options.get('samples'), 40)), 200)), scale=scale)
        for comb in report['combs']:
            lines.extend({'points': segment, 'color': '#8e5bc4'} for segment in comb['segments'])
            lines.append({'points': comb['envelope'], 'color': '#d9453b'})
            rows.append({'body': label, 'edge': comb['edge'], 'length_m': comb['length_m'], 'max_curvature': comb['max_curvature'], 'min_radius_m': comb['min_radius_m']})
    rows.sort(key=lambda row: -row['max_curvature'])
    return {'title': 'Curvature combs', 'summary': [['Curved edges', len(rows), ''], ['Tightest radius', rows[0]['min_radius_m'] if rows else None, 'm']],
            'rows': rows, 'columns': ['body', 'edge', 'length_m', 'max_curvature', 'min_radius_m'], 'overlay': {'lines': lines}}


def _continuity(bodies, options, everything=None):
    from mtstudio.kernel.geometry_surface_quality import continuity
    tolerance = max(_float(options.get('angle_tolerance_deg'), 0.1), 1e-6)
    samples = max(3, min(int(_float(options.get('samples'), 12)), 200))
    lines, rows, counts, legend = [], [], {'G0': 0, 'G1': 0, 'G2': 0}, None
    near = {}
    for pick in _picks(options):      # picked edges only: the edge nearest each point, judged between the two faces of its own body
        row = _pick_row(everything or bodies, pick)
        near.setdefault(row[0], (row, []))[1].append([float(c) for c in pick['point']])
    work = [(row, points) for row, points in near.values()] if near else [(row, None) for row in bodies]
    for (_, label, _, shape), points in work:
        report = continuity(shape, angle_tolerance_deg=tolerance, samples=samples, near=points)
        legend = report['legend']
        for key, value in report['counts'].items():
            counts[key] += value
        for row in report['edges']:
            if row['class'] != 'G0' or options.get('show_sharp', True):
                lines.append({'points': row['points'], 'color': row['color'], 'width': 3 if row['class'] != 'G0' else 1.5})
            if row['class'] != 'G0':
                rows.append({'body': label, 'edge': row['edge'], 'class': row['class'], 'stored': row['stored'], 'max_angle_deg': row['max_angle_deg'],
                             'curvature_jump': row['curvature_jump'], 'gap_m': row['gap_m']})
    return {'title': 'Continuity', 'summary': [['G0 edges (meet at an angle)', counts['G0'], ''], ['G1 edges (tangent)', counts['G1'], ''],
                                               ['G2 edges (curvature continuous)', counts['G2'], ''], ['Angle tolerance', tolerance, 'deg']],
            'rows': rows, 'columns': ['body', 'edge', 'class', 'stored', 'max_angle_deg', 'curvature_jump', 'gap_m'], 'overlay': {'lines': lines, 'legend': legend}}


def _contact(bodies, options):
    from mtstudio.kernel.geometry_body_checks import check_contact
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh
    tolerance = max(_float(options.get('tolerance'), 1e-6), 0.0)
    labels = {row[0]: row[1] for row in bodies}
    named = lambda group: [labels.get(str(item), str(item)) for item in group]      # ids or labels
    sets = [named(group) for group in options['sets'][:2]] if isinstance(options.get('sets'), list) and len(options['sets']) >= 2 else None
    exclude = [named(pair) for pair in options.get('exclude') or [] if isinstance(pair, (list, tuple)) and len(pair) == 2]
    budget = _float(options.get('budget_seconds'), 0)
    if not 0 <= budget < float('inf'):
        raise ValueError('The contact time budget must be a finite number of seconds, zero or greater')
    report = check_contact([(label, shape) for _, label, _, shape in bodies], tolerance, sets=sets, exclude=exclude, budget_seconds=budget)
    meshes = []
    for index, row in enumerate(report['touching']):
        if row['contact_area_m2'] > 0:
            meshes.append(_overlay_mesh(f'contact{index}', analysis_mesh(row.pop('patch'), lambda node: 0, angular=0.3)))
        else:
            row.pop('patch')
    rows = [{'a': row['a'], 'b': row['b'], 'state': 'touching', 'contact': row['kind'], 'contact_area_m2': row['contact_area_m2']} for row in report['touching']]
    rows += [{'a': row['a'], 'b': row['b'], 'state': 'overlapping', 'overlap_m3': row['overlap_m3']} for row in report['overlapping']]
    markers = [{'at': row['at_m'], 'label': '', 'color': '#e8b030'} for row in report['touching'] if row['kind'] != 'face' and row['at_m']]
    return {'title': 'Contact', 'summary': [['Pairs touching', len(report['touching']), ''], ['Pairs overlapping', len(report['overlapping']), ''],
                                            ['Contact area', sum(row['contact_area_m2'] for row in report['touching']), 'm2'], ['Pairs checked', report['pairs_checked'], ''],
                                            ['Touching means closer than', tolerance, 'm']] + (
                [['Search', 'Partial results: time budget reached', '']] if report.get('incomplete') else []),
            'rows': rows, 'columns': ['a', 'b', 'state', 'contact', 'contact_area_m2', 'overlap_m3'],
            'overlay': {'meshes': meshes, 'markers': markers, 'legend': {'type': 'classes', 'classes': [{'label': 'Contact face', 'color': '#e8b030'}]}}}


def _compare(root, path, bodies, options):
    from mtstudio.kernel.geometry_body_checks import compare_bodies
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh
    against = options.get('against') or 'bodies'

    def fuse(rows):
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        if len(rows) == 1:
            return rows[0][3]
        compound, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(compound)
        for row in rows:
            builder.Add(compound, row[3])
        return compound

    if against == 'bodies':
        a, b = options.get('a'), options.get('b')
        if not str(a or '').strip() and not str(b or '').strip():      # audit REV-013: nothing chosen yet: the first two bodies, said in the answer
            if len(bodies) < 2:
                raise ValueError('This model has one body: compare it with a version (Against: a version) or another model')
            a, b = bodies[0][1], bodies[1][1]
        first, second = _bodies_named(bodies, a), _bodies_named(bodies, b)
        before, after, names = fuse(first), fuse(second), (first[0][1], second[0][1])
    else:
        source = None
        if against == 'version':
            from mtstudio.studio import studio_versions
            parts = path.replace('\\', '/').split('/')
            if len(parts) < 3 or parts[0] != 'User Library':
                raise ValueError('Only models in a User Library project have versions to compare with')
            source = studio_versions.read(Path(root), parts[1], path, str(options.get('revision') or 'HEAD'))
            if source is None:
                raise ValueError('The model does not exist in that version')
            label = f"version {str(options.get('revision') or 'HEAD')[:10]}"
            other_path = path
        else:
            other_path, label = str(options.get('other') or ''), str(options.get('other') or '')
            if not other_path:
                raise ValueError('Choose the other model to compare with')
        from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
        result = evaluate_library_workspace(Path(root), {'source_path': other_path, **({'source': source} if source is not None else {})})
        others, _ = _bodies(result.get('wireframe', {}).get('meshes', []), None)
        before, after, names = fuse(others), fuse(bodies), (label, 'this model')
    tolerance = max(_float(options.get('tolerance'), 1e-12), 0.0)      # volume (m3) a change must exceed to count and be drawn
    show = str(options.get('show') or 'both').strip().lower()           # both | added (only what is in B) | removed (only what is in A)
    if show not in ('both', 'added', 'removed'):
        raise ValueError('show must be both, added or removed')
    colours = {'added': str(options.get('addedColor') or '#3aa05a'), 'removed': str(options.get('removedColor') or '#d9453b')}
    report = compare_bodies(before, after, tolerance)
    shapes = report.pop('shapes')
    meshes, classes = [], []
    for key, label in (('added', f'Added in {names[1]}'), ('removed', f'Removed (only in {names[0]})')):
        if show in ('both', key):
            classes.append({'label': label, 'color': colours[key]})
            if report[f'{key}_m3'] > max(tolerance, 1e-15):
                meshes.append(_overlay_mesh(key, analysis_mesh(shapes[key], lambda node, v=len(classes) - 1: v, angular=0.3)))
    summary = [['Before', names[0], ''], ['After', names[1], ''], ['Volume before', report['volume_before_m3'], 'm3'],
               ['Volume after', report['volume_after_m3'], 'm3'], ['Added', report['added_m3'], 'm3'], ['Removed', report['removed_m3'], 'm3'],
               ['Unchanged', report['kept_m3'], 'm3'], ['Same shape', 'yes' if report['same'] else 'no', '']]
    legend = {'type': 'classes', 'classes': classes}
    if options.get('deviation'):      # how far B's surface lies from A's, sampled `spacing` apart, coloured by distance
        from mtstudio.kernel.geometry_body_checks import deviation_map
        found = deviation_map(before, after, _float(options.get('spacing'), 0.0) or None)
        meshes = [_overlay_mesh('deviation', found['mesh'])]
        legend = {'type': 'range', 'min': 0.0, 'max': found['max_m'] or 1e-9, 'unit': 'm', 'label': 'Distance from before'}
        summary += [['Largest deviation', found['max_m'], 'm'], ['Mean deviation', found['mean_m'], 'm'], ['Sample spacing', found['spacing_m'], 'm'],
                    ['Samples', found['nodes'], '']]
    if options.get('meshMetrics'):
        from mtstudio.kernel.geometry_mesh_metrics import compare_meshes
        summary.extend(compare_meshes(analysis_mesh(before), analysis_mesh(after)))
    return {'title': 'Compare bodies', 'summary': summary, 'report': report, 'overlay': {'meshes': meshes, 'legend': legend, 'ghost': True}}


def _bodies_named(bodies, name):
    rows = [row for row in bodies if name is not None and str(name) in (row[0], row[1])]
    if not rows:
        raise ValueError('Choose the two bodies to compare')
    return rows


def _self_intersection(bodies, options):
    from mtstudio.kernel.geometry_body_checks import self_intersection
    rows, markers = [], []
    for _, label, _, shape in bodies:
        report = self_intersection(shape)
        rows.append({'body': label, 'self_intersecting': report['self_intersecting'], 'face_pairs': len(report['face_pairs'])})
        markers.extend({'at': pair['at_m'], 'label': f"{label}: faces {pair['faces'][0]} x {pair['faces'][1]}", 'color': '#d9453b'} for pair in report['face_pairs'][:200])
    return {'title': 'Self-intersection', 'summary': [['Bodies that cross themselves', sum(1 for row in rows if row['self_intersecting']), ''], ['Bodies checked', len(rows), '']],
            'rows': rows, 'columns': ['body', 'self_intersecting', 'face_pairs'], 'overlay': {'markers': markers}}


def _proximity(bodies, options):
    from mtstudio.kernel.geometry_body_checks import proximity
    distance = max(_float(options.get('distance'), 0.001), 1e-9)
    report = proximity([(label, shape) for _, label, _, shape in bodies], distance)
    lines = [{'points': row['points_m'], 'color': '#d9453b', 'width': 2} for row in report['close']]
    state = lambda name: sum(1 for row in report['close'] if row.get('state') == name)
    apart = [row['gap_m'] for row in report['close'] if row.get('state', 'close') == 'close']
    # audit REV-005: overlapping and touching pairs are named as such, and the smallest gap is the smallest real gap
    return {'title': 'Proximity', 'summary': [['Closer than', distance, 'm'], ['Pairs found', len(report['close']), ''], ['Of those, overlapping (see Interference)', state('overlapping'), ''],
                                              ['Of those, touching', state('touching'), ''], ['Smallest gap between parts apart', min(apart) if apart else None, 'm']],
            'rows': [{'a': row['a'], 'b': row['b'], 'state': row.get('state', 'close'), 'gap_m': row['gap_m']} for row in report['close']], 'columns': ['a', 'b', 'state', 'gap_m'], 'overlay': {'lines': lines}}


CLASH_CLASSES = [{'label': 'Open', 'color': '#d9453b'}, {'label': 'Accepted', 'color': '#8a949e'}]


def _interference(root, path, bodies, options):
    """The interference review: every overlap (and gap under the clearance), judged against the pairs a person accepted for this project
    (harness/allowances.py, the same list the Brief's check and the agents use). Each row carries what the panel needs to show and accept it."""
    from mtstudio.harness import allowances, guards
    from mtstudio.kernel.geometry_analysis import interference
    from mtstudio.kernel.mesh_origin import mark_parts
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh
    project, damaged, rules = guards.project_of(path), '', []
    try:
        rules = allowances.read(root, project) if project else []
    except ValueError as error:      # a damaged list must not hide a clash: every one is open, and the panel says why
        damaged = str(error)
    exclude = [pair for pair in options.get('exclude') or [] if isinstance(pair, (list, tuple)) and len(pair) == 2]
    set_a, set_b = ({str(name) for name in options.get(key) or []} for key in ('setA', 'setB'))
    if options.get('sets') and (set_a or set_b):      # audit REV-022: only pairs with one part in set A and the other in set B (B empty: every other part)
        if not set_a:
            raise ValueError('Choose the parts of set A')
        labels = [label for _, label, _, _ in bodies]
        across = lambda a, b: (a in set_a and (b in set_b if set_b else b not in set_a)) or (b in set_a and (a in set_b if set_b else a not in set_a))
        exclude += [[a, b] for i, a in enumerate(labels) for b in labels[i + 1:] if not across(a, b)]
    marked = mark_parts([mesh for _, _, mesh, _ in bodies], root)      # AS-124: every part against every other, inside a sub-assembly too
    found = interference([(mesh, shape) for mesh, (_, _, _, shape) in zip(marked, bodies)], ignore_same_group=False if options.get('same_group') else None, clearance=max(_float(options.get('clearance'), 0.0), 1e-6 if options.get('touching') else 0.0),
                         time_budget=min(max(_float(options.get('budget_seconds'), 30.0), 1.0), 600.0), exclude=exclude, keep_shapes=True)
    rows, meshes, markers, lines = [], [], [], []
    near = found.get('too_close', [])
    if not options.get('touching'):      # parts that rest on each other are how an assembly is held, not a missing clearance (Check contact lists them)
        near = [item for item in near if item['distance_m'] > 1e-6]
    touching = len(found.get('too_close', [])) - len(near)
    for item in [*found['interferences'], *near]:
        state, rule = allowances.judge(item, rules)
        gap = 'distance_m' in item
        row = {'a': item['a'], 'b': item['b'], 'problem': 'too close' if gap else 'overlap', 'state': state, 'reason': (rule or {}).get('reason', ''), 'on': (rule or {}).get('on', ''),
               'rule': [rule['a'], rule['b']] if rule else None}
        if gap:
            points = item.get('points_m') or []
            row.update(gap_m=item['distance_m'], at_m=[(p + q) / 2 for p, q in zip(*points)] if points else None, reach_m=max(item['distance_m'], 0.002))
        else:
            box = item['box_m']
            row.update(overlap_m3=None if item.get('unmeasured') else item['overlap_m3'], at_m=item['centre_m'], reach_m=max(box[i + 3] - box[i] for i in range(3)))
        if state == 'open' and item.get('meant'):      # a thread, a chain on its teeth: listed, but not one to look at
            row.update(state='expected', reason=item['meant'])
        if rule and state == 'changed':
            row['was'] = {key: rule[key] for key in ('max_volume_m3', 'min_gap_m') if key in rule}
        rows.append((row, item))
    order = {'changed': 0, 'open': 1, 'expected': 2, 'accepted': 3}
    rows.sort(key=lambda pair: order[pair[0]['state']])      # what still has to be judged first; the biggest first within each (as the check lists them)
    for number, (row, item) in enumerate(rows, 1):
        row['no'] = number
        tone = 1 if row['state'] in ('accepted', 'expected') else 0
        if item.get('shape') is not None:
            try:
                mesh = analysis_mesh(item['shape'], lambda node, tone=tone: tone, angular=0.4)
                meshes.append({**_overlay_mesh(f'clash{number}', mesh), 'row': number})
            except Exception:      # an overlap too thin to mesh still has its marker and its row
                pass
        elif item.get('points_m'):
            lines.append({'points': item['points_m'], 'color': CLASH_CLASSES[tone]['color'], 'width': 2, 'row': number})
        if row['at_m']:
            markers.append({'at': row['at_m'], 'label': '' if tone else str(number), 'color': CLASH_CLASSES[tone]['color'], 'row': number})
    rows = [row for row, _ in rows]
    names, seen = {label for _, label, _, _ in bodies}, {tuple(row['rule']) for row in rows if row['rule']}
    quiet = [rule for rule in rules if (rule['a'], rule['b']) not in seen and any(allowances._like(rule['a'], name) for name in names) and any(allowances._like(rule['b'], name) for name in names)]
    count = lambda state: sum(1 for row in rows if row['state'] == state)
    summary = [['To look at', count('open') + count('changed'), ''], *([['Of those, worse than accepted', count('changed'), '']] if count('changed') else []), *([['Meant to be there', count('expected'), '']] if count('expected') else []), ['Accepted', count('accepted'), ''],
               ['Pairs checked', f"{found['pairs_checked']} of {found['candidate_pairs']}", ''],
               *([['Not checked: pairs inside one part', found['same_group_pairs_left_out'], '']] if found['same_group_pairs_left_out'] else []),
               *([['Not checked: reference parts', found['reference_parts_left_out'], '']] if found['reference_parts_left_out'] else [])]
    if touching:
        summary.append(['Touching, not counted', touching, ''])
    # audit REV-004: what was and was not looked at, so the panel says "no overlaps" only when every pair was checked
    coverage = {'bodies': len(bodies), 'pairs_checked': found['pairs_checked'], 'candidate_pairs': found['candidate_pairs'], 'same_group_left_out': found['same_group_pairs_left_out'],
                'reference_left_out': found['reference_parts_left_out'], 'clearance_m': max(_float(options.get('clearance'), 0.0), 0.0), 'truncated': bool(found['truncated']),
                'sets': bool(options.get('sets') and (set_a or set_b))}
    return {'title': 'Interference', 'summary': summary, 'rows': rows, 'columns': ['no', 'a', 'b', 'problem', 'state'], 'can_accept': bool(project) and not damaged, 'truncated': found['truncated'], 'coverage': coverage,
            'quiet': [] if found['truncated'] or exclude or options.get('bodies') else quiet, 'notes': [damaged + ' Nothing counts as accepted until it is mended (Agentic > Brief > Rules).'] if damaged else [],
            'overlay': {'meshes': meshes, 'markers': markers, 'lines': lines, 'ghost': True, 'xray': True, 'legend': {'type': 'classes', 'classes': CLASH_CLASSES if rows else []}}}


def _hole_alignment(bodies, options):
    from mtstudio.kernel.geometry_hole_alignment import ALIGNED, GAP, hole_alignment
    report = hole_alignment([(label, shape) for _, label, _, shape in bodies], reach=max(_float(options.get('reach'), 0.0), 0.0),
                            gap=max(_float(options.get('gap'), GAP), 0.0), tolerance=max(_float(options.get('tolerance'), ALIGNED), 1e-7))
    rows, lines, markers = [], [], []
    for number, row in enumerate(report['misaligned'], 1):
        rows.append({'no': number, 'a': row['a'], 'b': row['b'], 'offset_m': row['offset_m'], 'angle_deg': row['angle_deg'], 'diameter_a_m': row['diameter_a_m'], 'diameter_b_m': row['diameter_b_m'],
                     'largest_pin_m': row['largest_pin_m'], 'shift_m': row['shift_m'], 'at_m': row['at_m'], 'reach_m': 2 * max(row['diameter_a_m'], row['diameter_b_m'])})
        lines += [{'points': points, 'color': color, 'width': 2, 'row': number} for points, color in zip(row['lines_m'], ('#d9453b', '#2f6fd6'))]
        markers.append({'at': row['at_m'], 'label': str(number), 'color': '#d9453b', 'row': number})
    return {'title': 'Hole alignment', 'summary': [['Out of line', len(rows), ''], ['In line', report['aligned'], ''], ['Holes found', report['holes'], ''], ['Parts with holes', report['bodies_with_holes'], '']],
            'rows': rows, 'columns': ['no', 'a', 'b', 'offset_m', 'angle_deg', 'diameter_a_m', 'diameter_b_m', 'largest_pin_m'],
            'overlay': {'lines': lines, 'markers': markers, **({'legend': {'type': 'classes', 'classes': [{'label': 'Axis in the first part', 'color': '#d9453b'}, {'label': 'Axis in the second part', 'color': '#2f6fd6'}]}} if rows else {})}}


def _geometry(bodies, options):
    from mtstudio.kernel.geometry_body_checks import extended_check
    report = extended_check([(label, shape) for _, label, _, shape in bodies])
    rows = [{'body': body['label'], **row} for body in report['bodies'] for row in body['rows']]
    markers = [{'at': face['at_m'], 'label': f"{face['kind']} face", 'color': '#e8b030'} for body in report['bodies'] for face in body['small_faces'][:200]]
    failed = sum(1 for row in rows if row['status'] == 'fail')
    return {'title': 'Geometry check', 'summary': [['Bodies', len(report['bodies']), ''], ['Failed tests', failed, ''], ['Warnings', sum(1 for row in rows if row['status'] == 'warn'), '']],
            'rows': rows, 'columns': ['body', 'test', 'status', 'detail'], 'contents': [{'body': b['label'], **b['contents']} for b in report['bodies']],
            'tolerances': [{'body': b['label'], **{f'{k} {s}': v[s] for k, v in b['tolerances'].items() for s in ('min', 'max')}} for b in report['bodies']],
            'overlay': {'markers': markers}}


def _repair(bodies, options):
    from mtstudio.kernel.geometry_body_checks import repair_report
    minimum = _float(options.get('minimum_size'), 0.0)
    report = repair_report([(label, shape) for _, label, _, shape in bodies], minimum_volume=minimum ** 3 if minimum else None)
    rows = [{'body': row['label'], 'valid': row['valid_before'], 'valid_after_repair': row['valid_after'], 'tolerance_m': row['tolerance_before'],
             'tolerance_after_m': row['tolerance_after'], 'small_faces': row['small_faces_before'], 'small_faces_after': row['small_faces_after'],
             'solids': row['solids'], 'small_solids': len(row['small_solids']), 'advice': '; '.join(row['advice'])} for row in report['bodies']]
    markers = [{'at': crumb['at_m'], 'label': 'small solid', 'color': '#d9453b'} for row in report['bodies'] for crumb in row['small_solids'][:200]]
    return {'title': 'Repair report', 'summary': [['Bodies', len(rows), ''], ['Invalid', sum(1 for row in rows if not row['valid']), ''],
                                                  ['With small solids', sum(1 for row in rows if row['small_solids']), '']],
            'rows': rows, 'columns': list(rows[0].keys()) if rows else [], 'overlay': {'markers': markers}}


# ---------------------------------------------------------------- source-only: the design and its dependencies
MODULE = re.compile(r'\bmodule\s+([\w.]+(?:\s*<[^>]*>)?)\s+([A-Za-z_]\w*)\s*;')
BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*(.+?)\s*;\s*$', re.DOTALL)
LET = re.compile(r'^\s*let\s+(?:[\w.<>]+\s+)?([A-Za-z_]\w*)\s*=\s*(.+?)\s*;\s*$', re.DOTALL)


def feature_graph(source):
    """The model's features (module instances and let values) in file order, each with its class, its bindings and what it uses; and what
    uses it. Read from the MT text: a binding that names another feature (`hole1.solid`, `width`) depends on it."""
    from mtstudio.language.mt_digest import KEEP
    from mtstudio.language.mt_source_document import mask, sections, statements
    features, order = {}, []
    try:
        rows = sections(source)
    except ValueError:
        rows = [{'name': 'algorithm', 'body': source}]
    for row in rows:
        if row['name'] != 'configuration':
            continue
        for found in re.finditer(r'\bparameter\s+[\w.<>]+\s+([A-Za-z_]\w*)', mask(row['body'])):
            name = found.group(1)
            features[name] = {'name': name, 'class': 'parameter', 'full_class': 'parameter', 'kind': 'parameter', 'bindings': {}, 'uses': [], 'used_by': []}
            order.append(name)
    texts = [text for row in rows if row['name'] not in KEEP and row['name'] != 'configuration' for text in statements(row['body'])]
    for text in texts:
        clean = '\n'.join(line for line in text.split('\n') if not line.strip().startswith('//'))
        found = MODULE.search(mask(clean))
        if found and MODULE.search(clean):
            found = MODULE.search(clean)
            name = found.group(2)
            features[name] = {'name': name, 'class': found.group(1).split('.')[-1], 'full_class': found.group(1), 'kind': 'module', 'bindings': {}, 'uses': [], 'used_by': []}
            order.append(name)
            continue
        bound = BINDING.match(clean)
        if bound and bound.group(1) in features:
            features[bound.group(1)]['bindings'][bound.group(2)] = re.sub(r'\s+', ' ', bound.group(3))
            continue
        let = LET.match(clean)
        if let:
            name = let.group(1)
            features[name] = {'name': name, 'class': 'let', 'full_class': 'let', 'kind': 'value', 'bindings': {'value': re.sub(r'\s+', ' ', let.group(2))}, 'uses': [], 'used_by': []}
            order.append(name)
    for name in order:
        text = ' '.join(features[name]['bindings'].values())
        for other in order:
            pattern = (r'\binputs\.' if features[other]['kind'] == 'parameter' else r'(?<![\w.])') + re.escape(other) + r'\b'
            if other != name and re.search(pattern, text):
                features[name]['uses'].append(other)
                features[other]['used_by'].append(name)
    return [features[name] for name in order]


def dependents(source, name, *, transitive=True):
    """Every feature that would change if `name` changed: those that use it, and (transitive) those that use them, in file order."""
    graph = {row['name']: row for row in feature_graph(source)}
    if name not in graph:
        raise ValueError(f'{name} is not a feature of this model')
    found, queue = [], list(graph[name]['used_by'])
    while queue:
        item = queue.pop(0)
        if item in found:
            continue
        found.append(item)
        if transitive:
            queue.extend(graph[item]['used_by'])
    order = list(graph)
    return sorted(found, key=order.index)


def _source(root, path):
    from mtstudio.studio.studio_library import library_source
    return library_source(Path(root), path)['source']


def _design(root, path, options):
    from mtstudio.language.mt_digest import digest
    source = options.get('source') or _source(root, path)
    graph = feature_graph(source)
    by_class = {}
    for row in graph:
        by_class[row['class']] = by_class.get(row['class'], 0) + 1
    from mtstudio.language import step_times
    took = step_times.known(path)      # audit REV-026: what each step took when it was last built in this Studio (SolidWorks' Performance Evaluation)
    rows = [{'feature': row['name'], 'class': row['class'], 'uses': ', '.join(row['uses']), 'used_by': ', '.join(row['used_by']), **({'build_ms': took.get(row['name'])} if took else {})} for row in graph]
    roots = [row['name'] for row in graph if not row['uses']]
    leaves = [row['name'] for row in graph if not row['used_by'] and row['kind'] == 'module']
    summary = [['Features', len(graph), ''], ['Classes used', len(by_class), ''], ['Start from nothing', ', '.join(roots[:12]), ''],
               ['Used by nothing (results)', ', '.join(leaves[:12]), '']]
    warnings, skipped = [], []
    if took:
        slow = sorted(((ms, name) for name, ms in took.items() if ms is not None), reverse=True)[:3]
        summary.append(['Slowest steps', ', '.join(f'{name} {ms:.0f} ms' for ms, name in slow) or 'none timed', ''])
        summary.append(['Build time of the steps', round(sum(ms for ms, _ in sorted(((ms, n) for n, ms in took.items() if ms is not None))) / 1000, 2), 's'])
    else:
        summary.append(['Step times', 'not known yet: build the model in this Studio first', ''])
    if options.get('sketchCounts'):
        summary.extend([['2D sketches', by_class.get('Sketch', 0), ''], ['3D sketches', by_class.get('Sketch3D', 0), '']])
    if options.get('timeline'):
        steps = [row['name'] for row in graph if row['kind'] == 'module' and not row['full_class'].startswith(('Geometry.Points.', 'Geometry.Planes.'))]
        summary.append(['Timeline', ' → '.join(steps) or 'No features', ''])
    if options.get('bodyList') or options.get('measures'):
        from mtstudio.kernel.geometry_export import _shapes, evaluated_meshes
        meshes, warnings = evaluated_meshes(Path(root), path)
        shapes, skipped = _shapes(meshes)
        named = [(_label(mesh, i), shape, mesh.get('density')) for i, (mesh, shape) in enumerate(shapes)]
        if options.get('bodyList'):
            summary.extend([['Bodies', len(named), ''], ['Body names', ', '.join(name for name, _, _ in named) or 'None', '']])
        if options.get('measures') and named:
            from mtstudio.kernel.geometry_body_checks import mass_properties_full
            whole = mass_properties_full(named)['assembly']
            summary.extend([['Volume', whole['volume_m3'], 'm3'], ['Surface area', whole['area_m2'], 'm2']])
    return {'title': 'Inspect design', 'summary': summary, 'warnings': warnings, 'skipped': skipped,
            'rows': rows, 'columns': ['feature', 'class', 'uses', 'used_by', *(['build_ms'] if took else [])], 'digest': digest(source) or '', 'classes': by_class, 'overlay': {}}


def _dependents(root, path, options):
    source = options.get('source') or _source(root, path)
    graph = feature_graph(source)
    name = options.get('feature') or (graph[0]['name'] if graph else None)
    if not name:
        raise ValueError('This model has no features')
    direct = next(row for row in graph if row['name'] == name)['used_by'] if any(row['name'] == name for row in graph) else []
    every = dependents(source, name)
    rows = [{'feature': row['name'], 'class': row['class'], 'how': 'directly' if row['name'] in direct else 'through ' + ', '.join(u for u in row['uses'] if u in every or u == name)}
            for row in graph if row['name'] in every]
    return {'title': 'Feature dependents', 'feature': name, 'features': [row['name'] for row in graph],
            'uses': next((row['uses'] for row in graph if row['name'] == name), []), 'dependents': every,
            'summary': [['Feature', name, ''], ['Uses', ', '.join(next((row['uses'] for row in graph if row['name'] == name), [])) or 'nothing', ''],
                        ['Used directly by', len(direct), ''], ['Changes with it in all', len(every), '']],
            'rows': rows, 'columns': ['feature', 'class', 'how'], 'overlay': {'highlight': [name], 'dependents': every}}


def _versions(root, path, options):
    from mtstudio.studio import studio_versions
    parts = path.replace('\\', '/').split('/')
    if len(parts) < 3 or parts[0] != 'User Library':
        return {'title': 'Versions', 'versions': [], 'summary': [], 'note': 'Only models in a User Library project have versions'}
    history = studio_versions.history(Path(root), parts[1], path, 30)
    return {'title': 'Versions', 'summary': [], 'versions': [{'hash': row['hash'], 'short': row['short'], 'subject': row['subject'], 'ago': row['ago']} for row in history['commits']]}


# ---------------------------------------------------------------- the front door
def _sheet_check(meshes, options=None):
    """Sheet check on the folded parts (audit SM-015, 2026-12-08: it was only a CSV): failing bends drawn as red lines, failing holes as markers.
    A bent plate drawn as a plain solid is asked about (`ask`), and checked once a person has said yes (options.as_sheet: the names of the parts)."""
    from mtstudio.kernel.geometry_sheet import sheet_check_overlay
    from mtstudio.studio.fitting_checks import as_sheet
    yes = (options or {}).get('as_sheet') or ()
    parts, ask, why = as_sheet(meshes, yes if yes is True else {str(name) for name in yes})
    asked = {**({'ask': ask} if ask else {}), **({'note': why} if why else {})}
    if not parts:      # audit REV-012: a model with no sheet part gets a plain empty answer, not a failure
        return {'title': 'Sheet check', 'summary': [['Sheet-metal parts', 0, '']], 'rows': [], 'columns': [], 'overlay': {}, **({} if ask else {'note': 'The model has no sheet-metal parts.'}), **asked}
    report = sheet_check_overlay(parts)
    return {'title': 'Sheet check', 'summary': [['Sheet-metal parts', report['parts'], ''], ['Warnings', report['warnings'], '']], **asked,
            'rows': report['rows'], 'columns': ['part', 'check', 'status', 'detail'], 'overlay': {'lines': report['lines'], 'markers': report['markers']}}


def run_analysis(root, path, kind, options=None, source=None):
    """One analysis of the model at `path`. With `source` it is run on that text (the draft on screen) instead of the saved file."""
    options = options or {}
    if kind not in KINDS:
        raise ValueError('Analysis must be one of: ' + ', '.join(KINDS))
    if kind in ('checklist', 'review-notes'):      # audit REV-020/021/023: the checks that apply, in one go; notes pinned to the model
        from mtstudio.studio import review_checklist
        result = review_checklist.run_checklist(root, path, options, source) if kind == 'checklist' else review_checklist.change_notes(root, path, options)
    elif kind == 'properties':      # audit REV-007: the Properties dialog's report, of the draft on screen when there is one (it read the saved file)
        from mtstudio.kernel.geometry_analysis import analyze_model
        from mtstudio.kernel.geometry_export import evaluated_meshes
        meshes, warnings = evaluated_meshes(Path(root), path) if source is None else evaluated_meshes(Path(root), path, source)
        result = analyze_model(Path(root), path, meshes=meshes, time_budget=1.0)
        result['warnings'] = [*warnings, *result.get('warnings', [])]
        result['measured'] = 'draft' if source is not None else 'saved'
    elif kind == 'design':
        result = _design(root, path, options)
    elif kind == 'dependents':
        result = _dependents(root, path, options)
    elif kind == 'versions':
        result = _versions(root, path, options)
    elif kind in ('stack', 'watched', 'quality'):      # sizes and limits of the project and how the steps are written, not the shapes on screen
        from mtstudio.studio import studio_checks
        result = {'stack': studio_checks.stack_up, 'watched': studio_checks.watched, 'quality': studio_checks.quality}[kind](root, path, options, source)
    else:
        from mtstudio.kernel.geometry_export import evaluated_meshes
        meshes, warnings = evaluated_meshes(Path(root), path) if source is None else evaluated_meshes(Path(root), path, source)
        if kind == 'measure' and isinstance(options.get('context'), dict):      # a part edited in its assembly: the parts around it can be measured to (DM-134)
            from mtstudio.studio.in_place import bodies_in
            meshes = [*meshes, *bodies_in(root, str(options['context'].get('assembly') or ''), str(options['context'].get('name') or ''), options['context'].get('source'))]
        everything, skipped = _bodies(meshes, None)
        bodies = everything if not options.get('bodies') else _bodies(meshes, options.get('bodies'))[0]
        handlers = {'measure': _measure, 'section': _section, 'mass': _mass, 'draft': _draft, 'thickness': _thickness, 'components': _components,
                    'curvature': _curvature, 'min-radius': _min_radius, 'isocurves': _isocurves, 'comb': _comb, 'control-points': _control_points, 'continuity': _continuity,
                    'contact': _contact, 'hole-alignment': _hole_alignment, 'self-intersection': _self_intersection, 'proximity': _proximity, 'geometry': _geometry, 'repair': _repair}
        if kind == 'sheet-check':      # reads the parts' sheet records, not their solids
            result = _sheet_check(meshes, options)
        elif kind == 'fitting':      # which checks fit this model, for the Checks tab: a single solid is read for bends
            from mtstudio.studio import fitting_checks
            text = source if source is not None else (Path(root) / path).read_text(encoding='utf-8-sig')
            result = {'title': 'Checks that fit', **fitting_checks.look_closer(fitting_checks.fitting(meshes, text), meshes)}
        elif kind == 'sheet-flat':      # the flat view beside the 3D, with its bend list (audit SM-012)
            from mtstudio.kernel.geometry_sheet_flatview import flat_view
            result = flat_view(meshes)
        elif kind == 'bodies':      # only the list of solids, for the panel's body choices
            result = {'title': 'Bodies', 'summary': [['Bodies', len(everything), '']]}
        elif kind in ('min-radius', 'isocurves', 'comb', 'control-points', 'continuity'):      # picked faces or edges come from any body
            result = handlers[kind](bodies, options, everything)
        elif kind in handlers:
            result = handlers[kind](everything if kind == 'measure' else bodies, options)
        elif kind in ('by-value', 'print-check', 'symmetry'):
            from mtstudio.studio import studio_checks
            result = {'by-value': studio_checks.by_value, 'print-check': studio_checks.print_checks, 'symmetry': studio_checks.symmetry_planes}[kind](bodies, options)
        elif kind == 'interference':
            result = _interference(root, path, bodies, options)
        elif kind == 'near-clash':      # after a mate: only the part it moved, against the parts near it
            from mtstudio.studio.near_clash import near_clash
            result = near_clash(root, path, source if source is not None else (Path(root) / path).read_text(encoding='utf-8'), bodies, options, warnings)
        elif kind == 'size-scheme':      # the sizes a drawing needs, drawn on the model (DM-146)
            from mtstudio.kernel.size_scheme import scheme
            from mtstudio.studio.size_tolerances import for_drawing
            sized, said = for_drawing(root, path, source if source is not None else (Path(root) / path).read_text(encoding='utf-8-sig'))
            result = {'title': 'Sizes a drawing needs', **scheme(meshes, sized), 'notes': said}
        elif kind == 'tolerance-status':      # which faces have their tolerances (DM-147)
            from mtstudio.studio.tolerance_status import tolerance_status
            result = tolerance_status(root, path, bodies, source if source is not None else (Path(root) / path).read_text(encoding='utf-8-sig'))
        elif kind == 'accessibility':
            result = _accessibility(bodies, options, everything)
        elif kind in ('zebra', 'environment'):
            result = _shaded(bodies, options, kind)
        else:
            result = _compare(root, path, everything, options)
        if kind in ('interference', 'hole-alignment') and len(everything) < 2:      # an empty result of one part is no good news: say why
            result['cannot'] = result['note'] = 'Needs two or more parts: this model has one.'
        result['warnings'], result['skipped'] = warnings, skipped
        result['bodies'] = [{'id': body, 'label': label} for body, label, _, _ in everything]
        from mtstudio.kernel.frames import frame_named, frames_of      # audit PF-038: the numbers in a named coordinate system
        result['frames'] = sorted(frames_of(meshes))
        if str(options.get('relativeTo') or '').strip():
            from mtstudio.studio.analysis_frames import in_frame
            result = in_frame(result, frame_named(meshes, str(options['relativeTo']).strip()))
    result['kind'] = kind
    result.setdefault('summary', [])
    result.setdefault('overlay', {})
    return result
