"""Display sampling of resolved geometry; no component/distribution logic."""
import math


def resolved_circle(center, plane_origin, normal, radius):
    if (len(center) != 3 or len(plane_origin) != 3 or len(normal) != 3
            or any(not math.isfinite(x) for x in [*center, *plane_origin, *normal, radius])
            or radius <= 1e-7 or sum(x*x for x in normal) < 1e-20):
        raise ValueError('Circle requires finite geometry, a nonzero normal and positive radius')
    off = sum((a-b)*n for a, b, n in zip(center, plane_origin, normal)) / math.sqrt(sum(x*x for x in normal))
    if abs(off) > 1e-7:
        raise ValueError(f'Circle center must lie on input plane: the centre ({", ".join(f"{v * 1000:.4g}" for v in center)}) mm is {off * 1000:.4g} mm '
                         f'off the plane through ({", ".join(f"{v * 1000:.4g}" for v in plane_origin)}) mm; give a centre point on that plane')
    return {'center': center, 'normal': normal, 'radius': radius}


def circle_samples(profile, segments=64):
    center, normal, radius = profile['center'], profile['normal'], profile['radius']
    reference = [0, 0, 1] if abs(normal[2]) < 0.9 else [1, 0, 0]
    u = [reference[1]*normal[2] - reference[2]*normal[1],
         reference[2]*normal[0] - reference[0]*normal[2],
         reference[0]*normal[1] - reference[1]*normal[0]]
    length = math.sqrt(sum(x*x for x in u))
    u = [x/length for x in u]
    v = [normal[1]*u[2] - normal[2]*u[1], normal[2]*u[0] - normal[0]*u[2], normal[0]*u[1] - normal[1]*u[0]]
    return [[center[axis] + radius*(math.cos(i*math.tau/segments)*u[axis] + math.sin(i*math.tau/segments)*v[axis])
             for axis in range(3)] for i in range(segments + 1)]
