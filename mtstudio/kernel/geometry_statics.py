"""Static stability: will the model, resting on the ground under its own weight, stay upright?

The footprint is the convex hull of everything touching the ground (vertices within a millimetre of the lowest point). The model
stays upright while the centre of mass lies above that footprint; the tilt it takes to tip over is, for each edge of the
footprint, atan(distance from the centre of mass to that edge / height of the centre of mass). Units are metres and degrees,
z is up. This is statics only: no friction, no sliding, no flexing, a rigid body on a flat floor.
"""
import math

GROUND_TOLERANCE = 0.001   # vertices this close to the lowest point count as touching the ground


def convex_hull(points):
    """Counter-clockwise hull of (x, y) points (Andrew's monotone chain); duplicates and collinear points are dropped."""
    unique = sorted(set((round(float(x), 9), round(float(y), 9)) for x, y in points))
    if len(unique) <= 2:
        return unique

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for point in unique:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    for point in reversed(unique):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def stability(contact_points, centre, ground_z):
    """Footprint, margin and tip angle for a rigid body whose centre of mass is `centre` (x, y, z) and which touches the ground at
    `contact_points` (x, y, z). Returns a dict; `supported` is False when the contact does not enclose an area."""
    hull = convex_hull([(p[0], p[1]) for p in contact_points])
    height = centre[2] - ground_z
    if len(hull) < 3:
        return {'supported': False, 'footprint': [list(p) for p in hull], 'height_of_centre_m': height,
                'reason': 'The model touches the ground at a point or along a line, so nothing keeps it upright.'}
    px, py = centre[0], centre[1]
    edges = []
    for i, a in enumerate(hull):
        b = hull[(i + 1) % len(hull)]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        margin = ((b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])) / length   # positive on the inside of a counter-clockwise hull
        tip = 90.0 if height <= 0 else math.degrees(math.atan2(margin, height))
        edges.append({'from': list(a), 'to': list(b), 'margin_m': margin, 'tip_angle_deg': tip})
    critical = min(edges, key=lambda edge: edge['margin_m'])
    inside = critical['margin_m'] >= 0
    return {'supported': True, 'footprint': [list(p) for p in hull], 'inside': inside, 'height_of_centre_m': height, 'margin_m': critical['margin_m'],
            'tip_angle_deg': max(0.0, critical['tip_angle_deg']) if inside else 0.0, 'critical_edge': [critical['from'], critical['to']], 'edges': edges}


def stability_report(meshes):
    """Run the stability check on evaluated meshes (the solids of a model), using the mass properties of those solids."""
    from mtstudio.kernel.geometry_analysis import mass_properties
    from mtstudio.kernel.geometry_export import _shapes
    parts, skipped = _shapes(meshes)
    if not parts:
        raise ValueError('Nothing to analyse: the model produced no reconstructible solids')
    mass = mass_properties(parts)
    vertices = [vertex for mesh in meshes for vertex in mesh.get('vertices', [])]
    if not vertices:
        raise ValueError('The model has no geometry to rest on the ground')
    ground = min(vertex[2] for vertex in vertices)
    contact = [vertex for vertex in vertices if vertex[2] <= ground + GROUND_TOLERANCE]
    by_mass = bool(mass['centre_of_mass_m'])
    centre = mass['centre_of_mass_m'] if by_mass else mass['centre_of_volume_m']
    notes = [] if by_mass else ['No part has a material, so the centre of volume is used as the centre of mass. Assign materials for a real mass distribution.']
    if mass['parts_without_material'] and by_mass:
        notes.append(f"{mass['parts_without_material']} part(s) without a material are left out of the centre of mass.")
    if skipped:
        notes.append(f'{len(skipped)} solid(s) could not be measured and are ignored.')
    result = stability(contact, centre, ground)
    return {**result, 'mass_kg': mass['total_mass_kg'], 'centre_of_mass_m': list(centre), 'by_mass': by_mass, 'ground_z_m': ground,
            'contact_points': len(contact), 'notes': notes, 'skipped': skipped}
