"""Direction from geometry for tools whose direction is three numbers (2026-11-24): Linear feature pattern (along an edge), Torus (its axis
from a round face or an edge: an O-ring on a shaft) and Plane on face (normal to another plane, or along an edge). directionFrom "xyz"
(the default) keeps the numbers, so saved models build the same. See geometry_direction_from.
"""
from mtstudio.kernel.geometry_direction_from import DIRECTION_INPUTS, resolve_direction


def _wrap(impl):
    return lambda raw: impl(resolve_direction(raw))


EXTENDS = {
    'linearFeaturePattern': (dict(DIRECTION_INPUTS), _wrap),
    'torus': (dict(DIRECTION_INPUTS), _wrap),
    'planeOnFace': (dict(DIRECTION_INPUTS), _wrap),
}
