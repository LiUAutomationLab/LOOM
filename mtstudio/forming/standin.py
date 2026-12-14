"""A stand-in for the forming simulation: a 200 x 200 x 1 mm sheet, pressed 11 mm by the crease wheel in the first 0.1 s, then folded
about the crease line (the Y axis) as the two cones turn. Each half is a rigid flap on a smooth hinge; the fold rate follows the cone speed.
Not physics-accurate: there is no contact, plasticity or springback. It is smooth, deterministic and cheap."""
import numpy as np

SIZE = 0.2                 # sheet side, m
WHEEL_DROP = 0.011         # crease wheel stroke, m, applied from t = 0 to 0.1 s
PUSH_TIME = 0.1            # s
HINGE_ZONE = 0.015         # m, half-width of the bend region around the crease
COUPLING = 0.45            # sheet fold angle per degree the cone has turned
TIMES = (0.0, 0.1, 1.0, 2.0, 3.0)   # the five snapshots the paper trains on


def grid(per_side):
    """Node positions of the undeformed sheet, shape (n, 2), at z = 0."""
    axis = np.linspace(-SIZE / 2, SIZE / 2, per_side)
    xs, ys = np.meshgrid(axis, axis)
    return np.stack([xs.ravel(), ys.ravel()], axis=1)


def _smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def simulate(left_speed, right_speed, time, xy):
    """Displacement (n, 3) of every node at `time` for cone speeds in deg/s (left negative, right positive)."""
    x, y = xy[:, 0], xy[:, 1]
    folding = max(time - PUSH_TIME, 0.0)
    press = WHEEL_DROP * min(time / PUSH_TIME, 1.0)
    dist = np.abs(x)
    zone = _smooth(dist / HINGE_ZONE)
    angle = np.where(x < 0, np.deg2rad(COUPLING * abs(left_speed) * folding), np.deg2rad(COUPLING * abs(right_speed) * folding)) * zone
    side = np.where(x < 0, -1.0, 1.0)
    dx = side * dist * (np.cos(angle) - 1.0)
    dz = -press * np.exp(-(x / 0.03) ** 2) + dist * np.sin(angle)    # the wheel presses the crease strip down, then the flaps rise
    dy = -0.05 * y * np.sin(angle) ** 2                              # a little shortening across the fold
    return np.stack([dx, dy, dz], axis=1)
