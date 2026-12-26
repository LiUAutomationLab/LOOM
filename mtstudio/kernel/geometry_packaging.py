"""Packaging figures of a container model (audit PRD-032): capacity, how many stack on a pallet, and which portions it holds.

Capacity is the volume inside the container's convex hull less its material: right for cups, tubs, boxes and jars, too high for a shape that
narrows in (a bottle's shoulder), and the reply says so. Stacking counts upright containers on a pallet (default 1200 x 800 mm, 1500 mm high) in
the better of the two turns, with a nest step (the height one more container adds when they nest; default: the full height, no nesting).
Portions (millilitres) are each matched against the capacity with the share of it they fill.
"""
from __future__ import annotations


def packaging_report(meshes, query=None):
    import numpy
    from scipy.spatial import ConvexHull
    from mtstudio.kernel.geometry_export import without_flats
    from mtstudio.kernel.geometry_kernel import _vertex_array
    query = query or {}
    meshes = [mesh for mesh in without_flats(meshes) if mesh.get('vertices')]
    if not meshes:
        raise ValueError('The model has no solid to measure: build the container first')
    points = numpy.vstack([_vertex_array(mesh['vertices']).reshape(-1, 3) for mesh in meshes])
    try:
        hull = ConvexHull(points).volume
    except Exception:
        raise ValueError('The container is flat or a line: it holds nothing')
    material = sum(float(mesh.get('volume') or 0.0) for mesh in meshes)
    low, high = points.min(axis=0), points.max(axis=0)
    size = (high - low) * 1000
    capacity_ml = max(0.0, hull - material) * 1e6

    def number(key, default):
        try:
            value = float(query.get(key) or default)
        except (TypeError, ValueError):
            raise ValueError(f'{key} must be a number')
        if value <= 0:
            raise ValueError(f'{key} must be above 0')
        return value
    pallet = [number('pallet_length', 1200), number('pallet_width', 800), number('pallet_height', 1500)]
    step = number('nest_step', size[2])
    per_layer = max(int(pallet[0] // size[0]) * int(pallet[1] // size[1]), int(pallet[0] // size[1]) * int(pallet[1] // size[0]))
    layers = 0 if size[2] > pallet[2] else 1 + int((pallet[2] - size[2]) // step)
    portions = []
    for text in str(query.get('portions') or '').replace(';', ',').split(','):
        if text.strip():
            try:
                ml = float(text.strip().lower().replace('ml', ''))
            except ValueError:
                raise ValueError('portions must be millilitres, for example 250, 500, 750')
            portions.append({'portion_ml': ml, 'fits': ml <= capacity_ml + 1e-9, 'fill_percent': round(100 * ml / capacity_ml, 1) if capacity_ml else None})
    return {'capacity_ml': round(capacity_ml, 1), 'material_cm3': round(material * 1e6, 2), 'size_mm': [round(float(v), 1) for v in size],
            'pallet_mm': pallet, 'nest_step_mm': round(step, 1), 'per_layer': per_layer, 'layers': layers, 'per_pallet': per_layer * layers,
            'portions': portions, 'note': 'Capacity from the convex hull less the material: too high for a shape that narrows in, such as a bottle shoulder.'}
