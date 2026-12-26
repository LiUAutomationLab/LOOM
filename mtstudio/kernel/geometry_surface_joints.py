"""How well a made surface meets its neighbours: the angle (G1) and the curvature (G2) measured along the edges it was asked to follow.

A blend, a match, a boundary surface or a loft that asks for G1 or G2 is measured after it is built. The closest of the ways to build it is kept, and
when even that one misses, the surface says where and by how much: a blend that promised "tangent" was 3 to 21 degrees off and nobody was told (2026-12-17).
"""
from __future__ import annotations

import math

import numpy as np

ANGLE = 0.5            # degrees: below this a joint reads as tangent in a reflection
CURVATURE = 0.05       # the share the curvature across the joint may differ by
STATIONS = 25
CORNER = 0.02          # the ends of an edge left out: two neighbours meeting at a corner may each ask for a tangent plane of its own


def _at(surface, point, along=None):
    """(point on the surface, unit normal, normal curvature across `along`) of a Geom_Surface nearest a point."""
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), surface)
    if not projection.NbPoints():
        return None
    u, v = projection.LowerDistanceParameters()
    d = lambda i, j: np.array(surface.DN(u, v, i, j).Coord())
    su, sv = d(1, 0), d(0, 1)
    normal = np.cross(su, sv)
    size = np.linalg.norm(normal)
    if size < 1e-14:
        return None
    normal /= size
    curvature = None
    if along is not None:
        across = np.cross(normal, along)
        length = np.linalg.norm(across)
        if length > 1e-12:
            a, b = np.linalg.lstsq(np.column_stack((su, sv)), across / length, rcond=None)[0]
            curvature = float(np.dot(normal, a * a * d(2, 0) + 2 * a * b * d(1, 1) + b * b * d(0, 2)))
    return projection.LowerDistance(), normal, curvature


def measure(face, joints):
    """[{'order', 'angle_deg', 'curvature', 'gap', 'at'}] for each (edge, neighbouring face, order): the worst along the edge, between `face` (a face or a shell of
    strips) and its neighbour."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surface_recipes import faces
    mine = [BRep_Tool.Surface_s(item) for item in faces(face)]
    out = []
    for edge, neighbour, order in joints:
        if neighbour is None or not order:
            continue
        curve, theirs = BRepAdaptor_Curve(edge), BRep_Tool.Surface_s(neighbour)
        first, last = curve.FirstParameter(), curve.LastParameter()
        row = {'order': order, 'middle': 0.0, 'angle_deg': 0.0, 'curvature': 0.0, 'gap': 0.0, 'at': None}
        for t in np.linspace(CORNER, 1 - CORNER, STATIONS):
            p, d = gp_Pnt(), gp_Vec()
            curve.D1(first + (last - first) * t, p, d)
            along = np.array(d.Coord())
            size = np.linalg.norm(along)
            if size < 1e-14:
                continue
            found = [hit for hit in (_at(surface, p.Coord(), along / size) for surface in mine) if hit]
            other = _at(theirs, p.Coord(), along / size)
            if not found or other is None:
                continue
            here = min(found, key=lambda hit: hit[0])
            cosine = float(np.dot(here[1], other[1]))
            angle = math.degrees(math.acos(min(1.0, abs(cosine))))
            row['gap'] = max(row['gap'], here[0])
            if angle >= row['angle_deg']:
                row['angle_deg'], row['at'] = angle, p.Coord()
            bend = 0.0
            if here[2] is not None and other[2] is not None:
                theirs_k = other[2] if cosine >= 0 else -other[2]
                scale = max(abs(here[2]), abs(theirs_k), 0.02 / (abs(last - first) * size + 1e-12))      # of a nearly flat joint a small difference is no difference
                bend = abs(here[2] - theirs_k) / scale
                row['curvature'] = max(row['curvature'], bend)
            if 0.13 < t < 0.87:
                row['middle'] = max(row['middle'], angle / ANGLE, bend / CURVATURE if order > 1 else 0.0)
        out.append(row)
    return out


def worst(rows):
    """One number to compare two ways of building the same surface by: 0 is exact."""
    return max([max(row['angle_deg'] / ANGLE, row['curvature'] / CURVATURE if row['order'] > 1 else 0.0) for row in rows] or [0.0])


def said(rows, what):
    """What to tell the person of the joints that miss what was asked; [] when they all meet it."""
    out = []
    for row in rows:
        where = ' near (' + ', '.join(f'{c * 1000:.4g}' for c in row['at']) + ') mm' if row['at'] else ''
        if row['angle_deg'] > ANGLE:
            out.append(f'The {what} should run on smoothly (G{row["order"]}) into its neighbour, but it meets it at {row["angle_deg"]:.2g} degrees{where}. '
                       'Often an edge beside it leaves in another direction there: draw that edge tangent to the neighbour, or ask for G0.')
        elif row['order'] > 1 and row['curvature'] > CURVATURE:
            out.append(f'The {what} is tangent to its neighbour, but its curvature is {row["curvature"] * 100:.0f} % off what G2 asks{where}.')
    return out


def best(ways, joints):
    """The first of several ways to build a surface that meets every joint, else the closest. A way is a function; one that raises ValueError is passed over."""
    kept, trouble = None, None
    for way in ways:
        try:
            made = way()
        except ValueError as error:
            trouble = trouble or error
            continue
        except Exception as error:      # Open CASCADE's own
            trouble = trouble or ValueError(f'Open CASCADE could not build it: {error}')
            continue
        if made is None:
            continue
        rows = measure(made, joints)
        if worst(rows) <= 1.0:
            return made
        score = max([row['middle'] for row in rows] or [0.0]) + worst(rows) / 10      # neighbours that disagree at a corner are missed there by any surface: the rest of the edge decides
        if kept is None or score < kept[0]:
            kept = (score, made)
    if kept is None:
        raise trouble or ValueError('The surface could not be built')
    return kept[1]
