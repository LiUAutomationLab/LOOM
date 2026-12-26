"""The checks marked on the model (Production audit PRD-026): what a check finds, drawn in the 3D view instead of only listed in a table.

check_overlay(meshes, check) gives an analysis overlay (ui/src/analysisOverlays.js): the faces a check names coloured by severity (red: cannot be made
as it is; amber: costly or risky), and a labelled marker at every place a row gives ("at x y z" in its detail) or, for a row with no place, at its
part. Faces are named by the radius check (radii under the limit), the mould check (faces with no draft or too little, undercuts) and the milling
check (holes narrower than the tool); the shop check draws the mould check's faces and every row's place. Rows that are ok are not drawn.
"""
from __future__ import annotations

import csv
import io
import re

COLOURS = {'fail': '#d32f2f', 'warn': '#ef9a1a'}
CLASS = {'fail': 0, 'warn': 1}
AT = re.compile(r'at (-?[0-9.]+)[ ,]+(-?[0-9.]+)[ ,]+(-?[0-9.]+)')
CHECKS = {'radiuscheck': 'Radius check', 'moldcheck': 'Mould check', 'shopcheck': 'Shop check', 'sheetcheck': 'Sheet check', 'weldcheck': 'Weld check',
          'holecheck': 'Hole check', 'camgcode': 'Milling'}


def _face_mesh(face, mesh_key, status):
    """{body, positions, normals, indices, values} of one face in model metres."""
    from mtstudio.kernel.geometry_make_exports import _triangles
    positions, normals, indices = [], [], []
    for _, points, triangles in _triangles(face):
        base = len(positions) // 3
        local = [[c / 1000 for c in p] for p in points]
        normal = [[0.0, 0.0, 0.0] for _ in local]
        for i, j, k in triangles:
            a, b, c = local[i], local[j], local[k]
            u = [b[m] - a[m] for m in range(3)]
            v = [c[m] - a[m] for m in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            for corner in (i, j, k):
                normal[corner] = [normal[corner][m] + n[m] for m in range(3)]
            indices += [base + i, base + j, base + k]
        for p, n in zip(local, normal):
            length = sum(x * x for x in n) ** 0.5 or 1.0
            positions += p
            normals += [x / length for x in n]
    return {'body': mesh_key, 'positions': positions, 'normals': normals, 'indices': indices, 'values': [CLASS[status]] * (len(positions) // 3)}


def _part_centres(meshes):
    """{label: centre in metres} of each part, from its bounding box."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.occ_compat import bbox_limits
    centres = {}
    pairs, _ = _shapes(meshes)
    for index, (mesh, shape) in enumerate(pairs):
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        x0, y0, z0, x1, y1, z1 = bbox_limits(box)
        for name in (mesh.get('label'), mesh.get('output_port'), mesh.get('id'), f'part {index + 1}'):
            if name:
                centres.setdefault(str(name), [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return centres


def _rows(meshes, check, opts=None):
    """[(part or check, check, status, detail)] of a check's own table, ok rows left out."""
    from mtstudio.kernel import geometry_make_exports as p6
    if check == 'radiuscheck':
        data = p6.radius_check(meshes, p6.options(opts or {}))
    elif check == 'moldcheck':
        from mtstudio.kernel.geometry_moldcheck import mold_check
        data = mold_check(meshes)
    elif check == 'camgcode':
        report = []
        p6.cam_gcode(meshes, p6.options(opts or {}), report)
        return [(line.split(':')[0], 'milling', 'warn', line.split(':', 1)[1].strip() if ':' in line else line) for line in report]
    else:
        import importlib
        from mtstudio.kernel.geometry_shopcheck import CHECKS as SHOP
        if check == 'shopcheck':      # every check of the shop check that applies
            found = []
            for entry in SHOP:
                try:
                    found += _rows(meshes, entry[4], opts)
                except ValueError:
                    continue
            return found
        entry = next((row for row in SHOP if row[4] == check), None)
        if entry is None:
            raise ValueError('check must be one of: ' + ', '.join(sorted(set(CHECKS))))
        data = getattr(importlib.import_module(f'mtstudio.kernel.{entry[2]}'), entry[3])(meshes)
    found = []
    for row in csv.DictReader(io.StringIO(data.decode('utf-8'))):
        status = str(row.get('status', '')).strip().lower()
        if status in CLASS:
            first = next(iter(row.values()), '')
            found.append((str(first), str(row.get('check') or check), status, str(row.get('detail') or '')))
    return found


def _faces(meshes, check, opts=None):
    """[(mesh, face, status, why)] of the faces a check names."""
    from mtstudio.kernel import geometry_make_exports as p6
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.geometry_kernel import _unique_faces
    marks = []
    if check == 'radiuscheck':
        limit = p6.options(opts or {})['minradius'] / 1000
        pairs, _ = _shapes(meshes)
        for mesh, shape in pairs:
            for face in _unique_faces(shape):
                found = p6.face_min_radius(face)
                if found and found[0] < limit - 1e-12:
                    marks.append((mesh, face, 'warn', f'radius {found[0] * 1000:.2f} mm'))
    if check in ('moldcheck', 'shopcheck'):
        from mtstudio.kernel.geometry_moldcheck import mold_report
        try:
            mold_report(meshes, marks)
        except ValueError:
            pass       # no plastic part: nothing to mark
    if check == 'camgcode':
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Cylinder
        tool = p6.options(opts or {})['tool'] / 2000
        pairs, _ = _shapes([mesh for mesh in meshes if not isinstance(mesh.get('sheet'), dict)])
        for mesh, shape in pairs:
            for face in _unique_faces(shape):
                surface = BRepAdaptor_Surface(face)
                if surface.GetType() == GeomAbs_Cylinder and surface.Cylinder().Radius() < tool - 1e-9:
                    marks.append((mesh, face, 'warn', f'hole {surface.Cylinder().Radius() * 2000:.1f} mm: under the {tool * 2000:g} mm tool'))
    return marks


def check_overlay(meshes, check='shopcheck', opts=None):
    """The overlay of a check: its faces coloured, its places marked, and the list of what it found."""
    if check not in CHECKS:
        raise ValueError('check must be one of: ' + ', '.join(CHECKS))
    rows = _rows(meshes, check, opts)
    centres = _part_centres(meshes)
    marks = _faces(meshes, check, opts)
    overlay_meshes, markers, seen = [], [], set()
    for mesh, face, status, why in marks:
        key = (id(face), why)
        if key in seen:
            continue
        seen.add(key)
        row = _face_mesh(face, str(mesh.get('id') or mesh.get('label') or mesh.get('output_port') or ''), status)
        if row['positions']:
            overlay_meshes.append(row)
            count = len(row['positions']) // 3
            centre = [sum(row['positions'][3 * i + m] for i in range(count)) / count for m in range(3)]
            markers.append({'at': centre, 'label': why, 'color': COLOURS[status], 'size': 0.8})
    for part, name, status, detail in rows:
        places = [[float(v) / 1000 for v in found] for found in AT.findall(detail)]
        if not places:
            if overlay_meshes:      # the coloured faces already show where; a second marker at the middle would only crowd them
                continue
            centre = centres.get(part.replace(' (no material: checked as plastic)', ''))
            places = [centre] if centre else []
        for at in places[:6]:
            markers.append({'at': at, 'label': name[:24], 'color': COLOURS[status]})      # short: the table beside it has the detail
    found = [{'part': part, 'check': name, 'status': status, 'detail': detail} for part, name, status, detail in rows]
    worst = 'fail' if any(r['status'] == 'fail' for r in found) else 'warn' if found or marks else 'ok'
    return {'overlay': {'meshes': overlay_meshes, 'markers': markers, 'legend': {'type': 'classes', 'classes': [{'color': COLOURS['fail']}, {'color': COLOURS['warn']}]}},
            'found': found, 'faces': len(overlay_meshes), 'status': worst, 'check': CHECKS[check]}
