"""The tolerance of a row of a stack-up read from the faces of a gap (audit DM-139): the size of the part that holds those two faces apart, when it has one."""
from __future__ import annotations

from pathlib import Path

SAME = 2e-6      # metres


def _apart(root, path, source) -> list[float]:
    """Every distance between two parallel flat faces of a part built alone."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from mtstudio.kernel.geometry_construct import planar
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_surface_recipes import faces
    out = []
    for mesh in evaluated_meshes(Path(root), path, source)[0]:
        flat = [planar(face) for face in faces(shape_of(mesh)) if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane]
        for number, (point, normal) in enumerate(flat):
            for other, way in flat[number + 1:]:
                if abs(abs(sum(a * b for a, b in zip(normal, way))) - 1) < 1e-6:
                    out.append(abs(sum((b - a) * n for a, b, n in zip(point, other, normal))))
    return out


def _written(text, size_m) -> dict | None:
    """A size's tolerance as a row of a stack has it, or None when a chain cannot use it (one side open)."""
    from mtstudio.harness.tolerance_stack import row_band
    try:
        band = row_band(text, size_m)
    except ValueError:
        return None
    if band['what'] == 'fit':
        return {'tolerance': text}
    return {'plus_m': band['plus_m'], 'minus_m': band['minus_m']} if min(band['plus_m'], band['minus_m']) >= 0 else None


def of_part(root, paths, size_m, texts=None) -> dict:
    """{'plus_m', 'minus_m' (or 'tolerance': a fit), 'held_by'} of the one toleranced size of these files that every pair of flat faces `size_m` apart goes with, or {}: changed a little in
    a copy, all of them must move with it. A size that only happens to be as long is not taken."""
    from mtstudio.studio.size_tolerances import moved, toleranced_sizes
    near = lambda rows, size: sum(abs(row - size) <= SAME / 4 for row in rows)
    for path in paths:
        source = (texts or {}).get(path) or (Path(root) / path).read_text(encoding='utf-8-sig')
        rows = [row for row in toleranced_sizes(source) if abs(row['size_m'] - size_m) <= SAME]
        before = near(_apart(root, path, source), size_m) if rows else 0
        for row in rows if before else ():
            delta = max(size_m * 0.004, 2e-5)
            try:
                after = _apart(root, path, moved(source, row, delta))
            except (ValueError, KeyError):
                continue
            written = _written(row['tolerance'], size_m)
            if written and not near(after, size_m) and near(after, size_m + delta):
                return {**written, 'held_by': f'{Path(path).stem} {row["name"]}'}
    return {}


def with_tolerances(root, path, source, proposed, meshes) -> dict:
    """The proposed rows with the tolerances of the parts they go through; `untold`: the rows that have none."""
    files = {mesh.get('label') or mesh['id']: [path, *dict.fromkeys(step['source_path'] for step in reversed(mesh.get('mt_call_chain') or ()) if step['source_path'].startswith('User Library/') and step['source_path'] != path)]
             for mesh in meshes}
    for row in proposed['rows']:
        found = of_part(root, reversed(files.get(row['name'], ())), row['size_m'], {path: source} if source else None)
        if found:
            row.update(found)
    return {**proposed, 'untold': [row['name'] for row in proposed['rows'] if 'held_by' not in row]}
