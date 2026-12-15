"""Members that fit between bodies made by other features (audit TR-008, 2026-12-13).

A cross bar drawn from the middle of one rail to the middle of the other stopped at their faces only when all three were lines of one Structural
member. Made as a feature of its own it knew nothing of the rails and ran into both: a 300 mm bar of SHS 40x40x3 shared 5412 mm3 with them. `fitTo`
names the bodies to stop at: each end that reaches one of them is cut where it meets it, the way Trim/extend does.
"""
from __future__ import annotations

import math


def _boxes_meet(a, b):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    boxes = []
    for shape in (a, b):
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        boxes.append(box)
    return not boxes[0].IsOut(boxes[1])


def _end_reach(spec, base, which, shape, wide):
    """How far along the member, from its other end, the body starts at this end (the member run on by one width): None when it does not get there."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.geometry_frame import _add, _mul, _span, _sub, _unit, _with_extension
    from mtstudio.kernel.geometry_kernel import _volume, native_solid, shape_of
    start, end = base['start'], base['end']
    travel = _unit(_sub(end, start)) if which == 'end' else _unit(_sub(start, end))
    key = 'ext1' if which == 'end' else 'ext0'
    length = math.dist(start, end)
    middle = _add(start, _mul(0.5, _sub(end, start)))
    # only the half at this end, run on by a width: a body at the far end is the other end's
    grown = native_solid({'op': 'trim', 'solid': _with_extension(spec, key, max(base.get(key, 0.0), wide)), 'origin': middle, 'normal': travel, 'keep': 'above'})
    piece = shape_of(grown)
    if not _boxes_meet(piece, shape):
        return None
    shared = BRepAlgoAPI_Common(piece, shape)
    if not shared.IsDone() or _volume(shared.Shape()) <= 1e-12:
        return None
    near = _span(shared.Shape(), travel)[0] - sum(a * b for a, b in zip(middle, travel))
    if near < 1e-6 and length > 0:
        raise ValueError('The member runs along or through a body it should fit between: draw its line from one body to the next')
    return near


def fit_members(solids, bodies):
    """`solids` with each end that reaches one of `bodies` cut where it meets it."""
    from mtstudio.kernel.geometry_frame import _base_member, _trim_to_body, diagonal_of
    from mtstudio.kernel.geometry_kernel import shape_of, spec_of
    shapes = [shape_of(body) for body in bodies]
    used, out = set(), []
    for number, solid in enumerate(solids, 1):
        base = _base_member(spec_of(solid))
        if base is None:
            raise ValueError(f'Fit between works on straight members: member {number} runs along a curve. Trim its ends with Trim/extend')
        for which in ('start', 'end'):
            reach = []
            for index, (body, shape) in enumerate(zip(bodies, shapes)):
                near = _end_reach(spec_of(solid), base, which, shape, diagonal_of(base))
                if near is not None:
                    reach.append((near, index))
            if not reach:
                continue
            used.update(index for _, index in reach)
            first = min(reach)[1]
            solid = _trim_to_body({'body': bodies[first], 'end': which}, solid, spec_of(solid), base)
        out.append(solid)
    return out, used


def fit_wrap(impl):
    """structural_members with `fitTo`."""
    def run(raw):
        result = impl(raw)
        bodies = [body for body in raw.get('fitTo') or [] if body]
        if not bodies:
            return result
        whole = isinstance(result, dict) and 'members' in result
        members, used = fit_members(result['members'] if whole else [result], bodies)
        # the ends that reach nothing are looked for over all members of the feature, told on the first
        index = raw.get('index')
        if whole or index == 0:
            everything = members if whole else impl({**raw, 'index': None})['members']
            met = used if whole else fit_members(everything, bodies)[1]
            missed = [str(n + 1) for n in range(len(bodies)) if n not in met]
            if missed:
                first = members[0]
                members[0] = {**first, 'warnings': [*(first.get('warnings') or []),
                                                    f"No member ends at body {' and '.join(missed)} of Fit between: draw the line to it, or take it out of the list"]}
        return {**result, 'members': members} if whole else members[0]
    return run
