"""What a cross-section resists: the second moments of area, section moduli and radii of gyration of a cut face.

The exact face (not its triangles) is integrated by Open CASCADE. All lengths are metres: second moments m4, section moduli m3. Two in-plane
axes are reported: the two model axes that lie in the plane when there are two, else the plane's own pair; and the principal pair, where the
product of area is zero (the stiffest and the weakest way to bend). No torsion constant is given: the polar moment I1 + I2 equals it only for a
round section.
"""
from __future__ import annotations

import math

NAMES = ('X', 'Y', 'Z')


def plane_axes(normal):
    """Two unit axes in the plane with this normal and their names: model axes when they lie in it, else u and v."""
    size = math.sqrt(sum(c * c for c in normal))
    n = [c / size for c in normal]
    main = max(range(3), key=lambda i: abs(n[i]))
    if abs(n[main]) > 1 - 1e-9:
        first, second = [i for i in range(3) if i != main]
        return tuple(float(i == first) for i in range(3)), tuple(float(i == second) for i in range(3)), (NAMES[first], NAMES[second])
    helper = min(range(3), key=lambda i: abs(n[i]))      # the model axis nearest to the plane, laid into it
    u = [float(i == helper) - n[helper] * n[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in u))
    u = [c / length for c in u]
    v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
    return tuple(u), tuple(v), (NAMES[helper] if abs(n[helper]) < 1e-9 else 'u', 'v')


def section_properties(faces, normal, outline):
    """`faces`: the cut faces (shapes), taken as one bonded section; `outline`: points of their borders, for the distance to the outermost fibre."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    total = GProp_GProps()
    for face in faces:
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        total.Add(props)
    area = abs(total.Mass())
    if not area > 0:
        raise ValueError('The plane cuts no material')
    centre = total.CentreOfMass()
    centre = [centre.X(), centre.Y(), centre.Z()]
    matrix = total.MatrixOfInertia()      # about the centroid, in the model axes; the mass is the area
    inertia = [[matrix.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)]
    u, v, names = plane_axes(normal)

    def form(a, b):
        return sum(a[r] * inertia[r][c] * b[c] for r in range(3) for c in range(3))
    iu, iv, iuv = form(u, u), form(v, v), -form(u, v)      # iu: the integral of v squared, bending about u
    middle, radius = (iu + iv) / 2, math.hypot((iu - iv) / 2, iuv)
    angle = 0.5 * math.atan2(-2 * iuv, iu - iv) if radius > max(iu, iv) * 1e-9 else 0.0      # from u to the strong principal axis
    one = [math.cos(angle) * a + math.sin(angle) * b for a, b in zip(u, v)]
    two = [-math.sin(angle) * a + math.cos(angle) * b for a, b in zip(u, v)]
    strong, weak = middle + radius, max(middle - radius, 0.0)

    def modulus(moment, across):      # the moment over the distance to the furthest border point, on either side
        fibre = max((abs(sum((p - c) * a for p, c, a in zip(point, centre, across))) for point in outline), default=0.0)
        return moment / fibre if fibre > 0 else None
    return {'area_m2': area, 'centroid_m': centre, 'axis_names': names, 'axes': [list(u), list(v)],
            'second_moment_m4': [iu, iv], 'product_m4': iuv, 'section_modulus_m3': [modulus(iu, v), modulus(iv, u)],
            'principal_m4': [strong, weak], 'principal_axes': [one, two], 'principal_angle_deg': math.degrees(angle),
            'principal_modulus_m3': [modulus(strong, two), modulus(weak, one)],
            'radius_of_gyration_m': [math.sqrt(strong / area), math.sqrt(weak / area)], 'polar_m4': strong + weak}
