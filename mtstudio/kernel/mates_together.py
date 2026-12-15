"""Mates made one after another on the same part hold together (gap audit 2026-12-13, AS-076). Each Constrain moved its part by the smallest move that met
its own mate, so a second one could undo the first: a bar put on one pin and then on another slid off the first instead of turning about it.

A Constrain leaves what it asked on the part (`holds`: the kind, its value and the two picked entities, the part's side moving with the part). A later one
whose own smallest move would break an earlier one is solved together with all of them, by the mate set's solver. When no pose meets them all the last one
wins, as before, and the earlier one is told as broken after the build (geometry_mate_check)."""
from __future__ import annotations

TOGETHER = ('coincident', 'distance', 'angle', 'parallel', 'perpendicular', 'tangent', 'concentric', 'insert', 'flush')
PORTS = ('kind', 'p', 'd', 'r', 'outside', 'outward', 'surface')
BROKEN = 1e-6      # lengths over the size of the picks, or radians
HELD = 1e-5        # still held: the check after the build allows 0.01 mm too. Sizes written to three decimals leave more than the solver's own error


def _plain(entity):
    return {key: (list(entity[key]) if isinstance(entity[key], (list, tuple)) else entity[key]) for key in PORTS if entity.get(key) is not None}


def asked(kind, landed, target, distance, angle, flip):
    """What this mate holds, for the ones after it; None for the kinds the solver has no words for."""
    return {'kind': kind, 'distance': distance, 'angle': angle, 'flip': bool(flip), 'a': _plain(landed), 'b': _plain(target)} if kind in TOGETHER else None


def moved(holds, trsf):
    from mtstudio.kernel.geometry_mechanism import move_entity
    return [{**row, 'a': _plain(move_entity(row['a'], trsf))} for row in holds]


def _rows(holds):
    return [(row['a'], row['b']) for row in holds], [{'kind': row['kind'], 'from': 1, 'to': 0, 'distance': row['distance'], 'angle': row['angle'], 'flip': row['flip']} for row in holds]


def _errors(holds):
    """How far each is from being met where the part stands now."""
    from mtstudio.kernel.geometry_mateset import solve
    entities, mates = _rows(holds)
    return solve(entities, mates, 1, fixed=(1,))['errors']


def together(earlier, mate, trsf):
    """The move that meets `mate` (its part side as the part stands now) and every earlier one: `trsf`, the mate's own smallest move, when that keeps
    them; else the pose the solver finds, from where the part stands and then from where `trsf` puts it; `trsf` again when there is none."""
    from OCP.gp import gp_Trsf
    if not earlier or mate is None:
        return trsf
    from mtstudio.kernel.geometry_mateset import MET, solve
    try:
        now = max(_errors(earlier))
        if now > HELD or max(_errors(moved(earlier, trsf))) <= max(BROKEN, now):      # broken before this one, or kept by it
            return trsf
        for first in (gp_Trsf(), trsf):
            entities, mates = _rows(moved([*earlier, mate], first))
            found = solve(entities, mates, 1)
            if max(found['errors']) <= MET * 10:
                rotation, shift, centre = found['poses'][0]
                offset = centre + shift - rotation @ centre
                move = gp_Trsf()
                move.SetValues(*(float(value) for row in range(3) for value in (*rotation[row], offset[row])))
                return move.Multiplied(first)
    except ValueError:      # a pair the solver does not take: the mates are done one after another, as they were
        pass
    return trsf
