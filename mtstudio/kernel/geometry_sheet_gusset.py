"""Sheet-metal gusset (SolidWorks' Sheet Metal Gusset): a stiffening dent pressed across a bend from its outside, so the inside of the bend gets a flat
ramp joining the two panels.

In the plane square to the bend (x along the bend's o, out of the panel it hangs on; y along its n, the side it bends to; the bend's inside start E at
the origin) the inside faces of the two panels meet at the inner virtual sharp S = (r tan(a/2), 0). The ramp runs from P = S - depth along the panel
to Q = S + height along the flange. Over the gusset's width the sheet becomes the strip between the ramp and the ramp moved one thickness outward
(the outside of the bend is pressed in); the two side walls, one thickness each, fill the corner up to the ramp. So, with A the open corner under the
ramp (above the inside faces) and B the part beyond the moved ramp: gusset = (sheet + A over width + 2t) - B over width.

The flat pattern is the blank as it was before the gusset (a form, like a dimple): unfold puts back the sheet inside the gusset's box.
"""
import math

from mtstudio.kernel.geometry_sheet import _add, _dot, _mul, _sub, sheet_of

ARC_SAMPLES = 24
GRIP = 0.3      # the corner region is drawn this many thicknesses into the bend's material, so the union joins across material


def _bend_near(sheet, point):
    """(index, bend, s) of the bend whose axis passes nearest `point` (s: how far along the bend the point is)."""
    best = None
    for index, bend in enumerate(sheet['bends']):
        rel = _sub(point, bend['start'])
        s = _dot(rel, bend['d'])
        if s < -1e-6 or s > bend['width'] + 1e-6:
            continue
        centre = _add(bend['start'], _mul(bend['radius'], bend['n']))
        off = _sub(_sub(point, centre), _mul(_dot(_sub(point, centre), bend['d']), bend['d']))
        distance = math.sqrt(_dot(off, off))
        if distance > bend['radius'] + 3 * bend['thickness']:
            continue
        if best is None or distance < best[0]:
            best = (distance, index, bend, s)
    if best is None:
        raise ValueError('A gusset goes across a bend: put the point on a bend (its round part), within the bend\'s length')
    return best[1:]


def _cross2(p, q):
    return p[0] * q[1] - p[1] * q[0]


def _meet(p, u, q, v):
    """Where the 2D line p + s u meets the line q + w v."""
    den = _cross2(u, v)
    if abs(den) < 1e-12:
        raise ValueError('The gusset ramp runs parallel to a face of the bend')
    s = _cross2((q[0] - p[0], q[1] - p[1]), v) / den
    return (p[0] + s * u[0], p[1] + s * u[1])


def gusset_sections(r, t, a, depth, height):
    """The two outlines in the bend's section plane: A (the open inside corner under the ramp, reaching into the material) and B (beyond the ramp
    moved one thickness outward, reaching out past the outside faces). Raises when the ramp does not reach past the bend."""
    tangent = r * math.tan(a / 2)
    if depth <= tangent + 0.1 * t or height <= tangent + 0.1 * t:
        raise ValueError(f'A gusset must reach past the bend: depth and height more than {(tangent + 0.1 * t) * 1000:g} mm (from the inside virtual sharp)')
    f = (math.cos(a), math.sin(a))
    S = (tangent, 0.0)
    P = (S[0] - depth, 0.0)
    Q = (S[0] + height * f[0], S[1] + height * f[1])
    C = (0.0, r)

    def on(radius, phi):
        return (C[0] + radius * math.sin(phi), C[1] - radius * math.cos(phi))
    grip = r + GRIP * t
    A = [P] + [on(grip, a * i / ARC_SAMPLES) for i in range(ARC_SAMPLES + 1)] + [Q]
    length = math.dist(P, Q)
    u = ((Q[0] - P[0]) / length, (Q[1] - P[1]) / length)
    outer_end = on(r + t, a)
    sharp = _meet((0.0, -t), (1.0, 0.0), outer_end, f)                      # the outside virtual sharp
    m = (u[1], -u[0])      # square to the ramp, toward the outside of the bend
    if m[0] * (sharp[0] - P[0]) + m[1] * (sharp[1] - P[1]) < 0:
        m = (-m[0], -m[1])
    shifted = (P[0] + t * m[0], P[1] + t * m[1])
    bottom = _meet(shifted, u, (0.0, -t), (1.0, 0.0))                     # the moved ramp on the panel's outside face
    side = _meet(shifted, u, outer_end, f)                                  # and on the flange's outside face
    middle = ((bottom[0] + side[0]) / 2, (bottom[1] + side[1]) / 2)
    away = (sharp[0] - middle[0], sharp[1] - middle[1])
    size = math.hypot(*away)
    far = (sharp[0] + 2 * t * away[0] / size, sharp[1] + 2 * t * away[1] / size)
    B = [bottom, far, side]
    return A, B, (P, Q)


def gusset(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A gusset is pressed into the folded sheet, not its flat pattern')
    t = sheet['thickness']
    _, bend, s = _bend_near(sheet, list(_point(raw['at'], 'at')))
    r, a = bend['radius'], bend['angle']
    if not math.radians(30) <= a <= math.radians(150):
        raise ValueError('A gusset stiffens a bend of 30 to 150 degrees')
    width = _num(raw['width'], 'width', positive=True)
    depth = _num(raw['depth'], 'depth', positive=True)
    height = _num(raw.get('height') or 0.0, 'height', nonnegative=True) or depth
    if s - width / 2 - t < -1e-9 or s + width / 2 + t > bend['width'] + 1e-9:
        raise ValueError(f'The gusset ({width * 1000:g} mm wide, with its {t * 1000:g} mm side walls) runs off the end of the bend: move it along the bend or make it narrower')
    A, B, _ = gusset_sections(r, t, a, depth, height)
    E, o, n, d = bend['start'], bend['o'], bend['n'], bend['d']

    def prism(outline, half):
        start = _add(E, _mul(s - half, d))
        return {'op': 'extrude', 'coordinates': [_add(start, _mul(x, o), _mul(y, n)) for x, y in outline], 'vector': _mul(2 * half, d)}
    corner, press = prism(A, width / 2 + t), prism(B, width / 2)
    before = spec_of(solid)
    spec = {'op': 'boolean', 'kind': 'difference', 'a': {'op': 'boolean', 'kind': 'union', 'a': before, 'b': corner}, 'b': press}
    result = _carry(native_solid(spec), solid)
    region = {'op': 'boolean', 'kind': 'union', 'a': corner, 'b': prism(B, width / 2 + t)}
    result['sheet'] = {**sheet, 'restore': [*(sheet.get('restore') or []), {'region': region, 'before': before}]}
    return result


def restored(folded, sheet):
    """The folded sheet with what each gusset pressed put back (for the flat pattern)."""
    for item in sheet.get('restore') or []:
        folded = {'op': 'boolean', 'kind': 'union', 'a': {'op': 'boolean', 'kind': 'difference', 'a': folded, 'b': item['region']},
                  'b': {'op': 'boolean', 'kind': 'intersection', 'a': item['before'], 'b': item['region']}}
    return folded
