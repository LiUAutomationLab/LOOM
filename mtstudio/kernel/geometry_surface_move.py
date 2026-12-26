"""Surfaces moved, turned, scaled and mirrored, and read by the curve operations as a body is.

Half of a symmetric product is drawn once and mirrored, and the next patch starts from the edge of the last one: until 2026-12-17 both answered
"Surface cannot bind to Solid". A moved surface keeps the recipe of the one it was made from, so it trims, joins, thickens and exports exactly."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_surface_recipes import edges_of, faces, kind, make, recipe_of, shape

CREASE = (0.5, 20.0)      # degrees: a seam between two halves that was probably meant to be smooth


def transformation(steps):
    """The gp_Trsf of a list of steps, the first applied first."""
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    whole = gp_Trsf()
    for step in steps:
        part = gp_Trsf()
        if 'shift' in step:
            part.SetTranslation(gp_Vec(*step['shift']))
        elif 'turn' in step:
            a, b, angle = step['turn']
            part.SetRotation(gp_Ax1(gp_Pnt(*a), gp_Dir(*(q - p for p, q in zip(a, b)))), angle)
        elif 'scale' in step:
            about, factor = step['scale']
            part.SetScale(gp_Pnt(*about), factor)
        else:
            point, normal = step['mirror']
            part.SetMirror(gp_Ax2(gp_Pnt(*point), gp_Dir(*normal)))
        whole = part.Multiplied(whole)
    return whole


@kind('moved')
def _moved(r):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    return BRepBuilderAPI_Transform(shape(r['surface']), transformation(r['steps']), True).Shape()


def op_move_surface(raw):
    from mtstudio.kernel.geometry_kernel import _line, _num, _point
    recipe, steps = recipe_of(raw['surface'], 'Move surface'), []
    scale = _num(raw.get('scale') if raw.get('scale') is not None else 1.0, 'scale', positive=True)
    if abs(scale - 1) > 1e-12:
        steps.append({'scale': [list(_point(raw['about'], 'about')) if raw.get('about') else [0.0, 0.0, 0.0], scale]})
    angle = _num(raw.get('angle') or 0.0, 'angle')
    if abs(angle) > 1e-12:
        if not isinstance(raw.get('axis'), dict):
            raise ValueError('An angle needs an axis to turn about')
        start, end = _line(raw['axis'])
        steps.append({'turn': [list(start), list(end), angle]})
    shift = [_num(raw.get(name) or 0.0, name) for name in ('dx', 'dy', 'dz')]
    if any(abs(c) > 1e-12 for c in shift):
        steps.append({'shift': shift})
    if not steps:
        return {'surface': raw['surface']}
    return {'surface': make({'kind': 'moved', 'surface': recipe, 'steps': steps}, 'moved surface')}


def mirror_plane(raw, what='Mirror surface'):
    from mtstudio.kernel.geometry_kernel import _direction, _point
    if raw.get('plane'):
        return list(_point({'coordinates': raw['plane']['origin']}, 'plane origin')), list(_direction(raw['plane']['normal'], 'plane normal'))
    if raw.get('point'):
        return list(_point(raw['point'], 'point')), list(_direction([raw.get('nx') or 0, raw.get('ny') or 0, raw.get('nz') or 0], 'normal'))
    raise ValueError(f'{what} needs a plane, or a point and a normal (nx, ny, nz)')


def seam(recipe, point, normal):
    """(how many edges of the surface lie in the mirror plane, the worst angle its two halves meet at there, in degrees)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_surface_recipes import face_normal
    count, worst = 0, 0.0
    for face in faces(shape(recipe)):
        for edge in edges_of(face):
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            rows = [curve.Value(first + (last - first) * t).Coord() for t in (0.02, 0.25, 0.5, 0.75, 0.98)]
            if any(abs(sum((c - o) * n for c, o, n in zip(row, point, normal))) > 1e-5 for row in rows):
                continue
            count += 1
            for row in rows:
                lean = abs(sum(a * b for a, b in zip(face_normal(face, list(row)), normal)))
                worst = max(worst, 2 * math.degrees(math.asin(min(1.0, lean))))
    return count, worst


def op_mirror_surface(raw):
    from mtstudio.kernel.geometry_upto import flag
    recipe = recipe_of(raw['surface'], 'Mirror surface')
    point, normal = mirror_plane(raw)
    image = {'kind': 'moved', 'surface': recipe, 'steps': [{'mirror': [point, normal]}]}
    if not flag(raw.get('join')):
        return {'surface': make(image, 'mirrored surface')}
    count, angle = seam(recipe, point, normal)
    if not count:
        raise ValueError('The surface has no edge in the mirror plane, so its two halves do not meet: draw the half up to the plane, trim it there, or leave join off')
    value = make({'kind': 'sew', 'surfaces': [recipe, image], 'tolerance': 1e-5}, 'mirrored surface')
    if CREASE[0] < angle < CREASE[1]:
        value['warnings'] = [*(value.get('warnings') or []), f'The two halves meet at a crease of {angle:.2g} degrees in the mirror plane. For one smooth surface, '
                             'draw every section square to the plane where it reaches it.']
    return {'surface': value}


# ---------------------------------------------------------------- curves read from a surface as from a body
def _make_skin(spec):
    return shape(spec['surface'])


def as_body(surface, what):
    """A surface in the place of a body, for an operation that only reads faces and edges. Never an output: it has no volume."""
    return {'build': {'op': 'skin', 'surface': recipe_of(surface, what)}}


def reads_surface(*pairs):
    """An operation that takes a body also takes a surface in its place: pairs of (the body input, the surface input)."""
    def wrap(impl):
        def run(raw):
            raw = dict(raw)
            for body, surface in pairs:
                if raw.get(surface):
                    if raw.get(body):
                        raise ValueError(f'Give {body} or {surface}, not both')
                    raw[body] = as_body(raw[surface], 'This curve')
                elif not raw.get(body):
                    raise ValueError(f'Pick a body ({body}) or a surface ({surface})')
            return impl(raw)
        return run
    return wrap
