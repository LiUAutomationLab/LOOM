"""Move to touch (Geometry.Operations.MoveToTouch): a solid moved along a direction until it touches another, then into it by an overlap.

The chess runs (docs/harness/21, class gap 3) placed every piece by worked-out coordinates, and the commonest failure on every route was a
piece beside or above the body it should join: the queen's top ball 4 mm above her, the king's cross bars 3 mm off. Face-to-face mates
(AlignSolid, MateSolid) need flat faces; a ball on a dome has none. This places by contact: "the ball, dropped onto the body, 1 mm in".

The travel is found by stepping along the direction by the distance between the two shapes: a step that long cannot pass through the
target, and the steps shrink to nothing as the shapes meet, so the contact is exact for any shapes, flat or curved."""
from __future__ import annotations

import math

STEPS = 200
TOUCH_M = 1e-7


def op_move_to_touch(raw):
    from mtstudio.kernel.true_distance import distance as true_distance
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_arrange import _frame_move, _translation
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.kernel_options import moved_shape
    way = [_num(raw.get(key, default), key) for key, default in (('nx', 0.0), ('ny', 0.0), ('nz', -1.0))]
    size = math.sqrt(sum(c * c for c in way))
    if size < 1e-12:
        raise ValueError('The direction to move in is (0, 0, 0): give nx, ny, nz (down is 0, 0, -1)')
    way = [c / size for c in way]
    overlap = _num(raw.get('overlap', 0.0), 'overlap')
    moving = gc.shape_of_input(raw.get('solid'))
    fixed = gc.shape_of_input(raw.get('target'), 'target')

    def gap(travel):
        measure = true_distance(moved_shape(moving, _translation([c * travel for c in way])), fixed)
        if not measure.IsDone():
            raise ValueError('The distance between the two solids could not be measured')
        return measure.Value()
    limit = 2 * _span(moving, fixed)
    travel, now = 0.0, gap(0.0)
    for _ in range(STEPS):
        if now <= TOUCH_M:
            break
        travel += now
        if travel > limit:
            raise ValueError(f'Moved along ({", ".join(f"{c:.3g}" for c in way)}) the solid never touches the target (it passes '
                             f'beside it): give the direction from the solid towards the target')
        after = gap(travel)
        if after >= now - 1e-12:      # moving that way does not bring them closer: it is going away
            raise ValueError(f'Moved along ({", ".join(f"{c:.3g}" for c in way)}) the solid goes away from the target: reverse the '
                             f'direction (nx, ny, nz)')
        now = after
    shift = [c * (travel + overlap) for c in way]
    return _frame_move(raw['solid'], _translation(shift))


def _span(*shapes) -> float:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    for shape in shapes:
        BRepBndLib.Add_s(shape, box, False)
    from mtstudio.kernel.geometry_kernel import bbox_limits
    limits = bbox_limits(box)
    return math.dist(limits[:3], limits[3:])


KERNEL_OPS = {
    'moveToTouch': ({'solid': 'Solid', 'target': 'Solid', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'overlap': 'Length'}, {'solid': 'Solid'},
                    {key: 'inputs.' + key for key in ('solid', 'target', 'nx', 'ny', 'nz', 'overlap')}, op_move_to_touch,
                    'Move a solid along a direction until it touches another, then into it by an overlap: placing by contact'),
}
