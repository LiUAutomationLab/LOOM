"""ISO metric screw threads (ISO 261 sizes, ISO 68-1 basic profile): the data, and true helical thread solids.

Data. THREADS holds each size's nominal diameter and its coarse and fine pitches. `thread_spec` turns a size, a pitch choice (coarse, fine or a number in mm)
and a tolerance class into the diameters a fabricator needs: major, pitch, minor (external and internal), tap drill and tensile stress area.

Geometry. The basic profile is a 60 degree V with a flat crest of P/8; the helical ridge that makes an external thread, and the helical groove cut for an
internal one, are one shape: narrow at the major diameter, widening inward along 30 degree flanks. detail "cosmetic" makes the plain minor-diameter rod or
tap-drill bore and only records the thread in the part's properties; "modeled" sweeps the real helix (slower, much larger in the viewer).

Tolerance classes: external 6g (default), 6h, 6e; internal 6H (default), 6G. The fundamental deviation shifts the major diameter (es = -(15 + 11 P) um for g,
0 for h, -(50 + 11 P) um for e; EI = +(15 + 11 P) um for G) with P in millimetres."""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import math

# size: (nominal diameter mm, coarse pitch, fine pitches)
THREADS = {
    'M1.6': (1.6, 0.35, (0.2,)), 'M2': (2.0, 0.4, (0.25,)), 'M2.5': (2.5, 0.45, (0.35,)), 'M3': (3.0, 0.5, (0.35,)), 'M4': (4.0, 0.7, (0.5,)),
    'M5': (5.0, 0.8, (0.5,)), 'M6': (6.0, 1.0, (0.75,)), 'M8': (8.0, 1.25, (1.0, 0.75)), 'M10': (10.0, 1.5, (1.25, 1.0, 0.75)),
    'M12': (12.0, 1.75, (1.5, 1.25, 1.0)), 'M14': (14.0, 2.0, (1.5, 1.25, 1.0)), 'M16': (16.0, 2.0, (1.5, 1.0)), 'M18': (18.0, 2.5, (2.0, 1.5, 1.0)),
    'M20': (20.0, 2.5, (2.0, 1.5, 1.0)), 'M22': (22.0, 2.5, (2.0, 1.5, 1.0)), 'M24': (24.0, 3.0, (2.0, 1.5, 1.0)), 'M27': (27.0, 3.0, (2.0, 1.5, 1.0)),
    'M30': (30.0, 3.5, (3.0, 2.0, 1.5, 1.0)), 'M36': (36.0, 4.0, (3.0, 2.0, 1.5)), 'M42': (42.0, 4.5, (3.0, 2.0, 1.5)), 'M48': (48.0, 5.0, (3.0, 2.0, 1.5)),
    'M56': (56.0, 5.5, (4.0, 3.0, 2.0)), 'M64': (64.0, 6.0, (4.0, 3.0, 2.0)),
}
SIZES = tuple(THREADS)
EXTERNAL_CLASSES = ('6g', '6h', '6e')
INTERNAL_CLASSES = ('6H', '6G')
DETAILS = ('cosmetic', 'modeled')
HANDS = ('right', 'left')
H_FACTOR = math.sqrt(3) / 2


# Unified inch threads (ASME B1.1): size: (nominal diameter in inches, UNC threads per inch, UNF threads per inch)
UNIFIED = {
    '#1': (0.0730, 64, 72), '#2': (0.0860, 56, 64), '#3': (0.0990, 48, 56), '#4': (0.1120, 40, 48), '#5': (0.1250, 40, 44), '#6': (0.1380, 32, 40), '#8': (0.1640, 32, 36),
    '#10': (0.1900, 24, 32), '#12': (0.2160, 24, 28), '1/4': (0.25, 20, 28), '5/16': (0.3125, 18, 24), '3/8': (0.375, 16, 24), '7/16': (0.4375, 14, 20), '1/2': (0.5, 13, 20),
    '9/16': (0.5625, 12, 18), '5/8': (0.625, 11, 18), '3/4': (0.75, 10, 16), '7/8': (0.875, 9, 14), '1': (1.0, 8, 12), '1-1/8': (1.125, 7, 12), '1-1/4': (1.25, 7, 12),
    '1-3/8': (1.375, 6, 12), '1-1/2': (1.5, 6, 12), '1-3/4': (1.75, 5, None), '2': (2.0, 4.5, None),
}
# Pipe threads: size: (family, major diameter in mm, threads per inch). G is parallel BSP (ISO 228-1, 55 degrees), R is tapered BSP (ISO 7-1, 55 degrees, 1:16, the
# diameter is that at the gauge plane) and NPT is the American taper (ASME B1.20.1, 60 degrees, 1:16, the pipe's outside diameter).
_BSP = (('1/8', 9.728, 28), ('1/4', 13.157, 19), ('3/8', 16.662, 19), ('1/2', 20.955, 14), ('3/4', 26.441, 14), ('1', 33.249, 11), ('1-1/4', 41.910, 11), ('1-1/2', 47.803, 11), ('2', 59.614, 11))
_NPT = (('1/8', 0.405, 27), ('1/4', 0.540, 18), ('3/8', 0.675, 18), ('1/2', 0.840, 14), ('3/4', 1.050, 14), ('1', 1.315, 11.5), ('1-1/4', 1.660, 11.5), ('1-1/2', 1.900, 11.5), ('2', 2.375, 11.5))
PIPE = {**{f'G{k}': ('G', d, n) for k, d, n in _BSP}, **{f'R{k}': ('R', d, n) for k, d, n in _BSP}, **{f'NPT{k}': ('NPT', d * 25.4, n) for k, d, n in _NPT}}
FAMILIES = {   # profile flank half angle, taper (change of diameter per length), thread height / pitch for the external minor and internal minor, pitch-diameter drop / pitch
    'M': {'angle': 30.0, 'taper': 0.0, 'name': 'ISO metric', 'standard': 'ISO 261 / ISO 68-1', 'external': ('6g', '6h', '6e'), 'internal': ('6H', '6G'), 'defaults': ('6g', '6H')},
    'UN': {'angle': 30.0, 'taper': 0.0, 'name': 'Unified inch', 'standard': 'ASME B1.1', 'external': ('2A', '3A', '1A'), 'internal': ('2B', '3B', '1B'), 'defaults': ('2A', '2B')},
    'G': {'angle': 27.5, 'taper': 0.0, 'name': 'BSP parallel', 'standard': 'ISO 228-1', 'external': ('A', 'B'), 'internal': ('A',), 'defaults': ('A', 'A')},
    'R': {'angle': 27.5, 'taper': 1 / 16, 'name': 'BSP taper', 'standard': 'ISO 7-1', 'external': ('std',), 'internal': ('std',), 'defaults': ('std', 'std')},
    'NPT': {'angle': 30.0, 'taper': 1 / 16, 'name': 'NPT taper', 'standard': 'ASME B1.20.1', 'external': ('std',), 'internal': ('std',), 'defaults': ('std', 'std')},
}
PIPE_SIZES = tuple(PIPE)
INCH_SIZES = tuple(UNIFIED)


def _lookup(size):
    """(key, family, nominal diameter mm, coarse pitch mm, fine pitches mm) for any size: metric M6, inch 1/4 or #10, pipe G1/4, R1/4 or NPT1/4."""
    key = str(size).strip().upper().replace(' ', '')
    if key in THREADS:
        nominal, coarse, fine = THREADS[key]
        return key, 'M', nominal, coarse, fine
    if key in UNIFIED:
        inches, unc, unf = UNIFIED[key]
        return key, 'UN', inches * 25.4, 25.4 / unc, (25.4 / unf,) if unf else ()
    if key in PIPE:
        family, major, tpi = PIPE[key]
        return key, family, major, 25.4 / tpi, ()
    raise ValueError(f"No ISO thread called {size!r}. Sizes: {', '.join(SIZES)}; inch such as 1/4 or #10; pipe such as G1/4, R1/4 or NPT1/4")


def pitch_of(size, choice='coarse'):
    """The pitch in mm for a size: 'coarse' (UNC for inch), 'fine' (the finest listed, UNF for inch), or a number (it must be one of the size's listed pitches)."""
    key, family, nominal, coarse, fine = _lookup(size)
    text = str(choice or 'coarse').strip().lower().replace('mm', '').strip()
    if text in ('', 'coarse'):
        return coarse
    if text == 'fine':
        if not fine:
            raise ValueError(f'{key} has no fine pitch')
        return fine[0]
    try:
        value = float(text)
    except ValueError:
        raise ValueError("pitch must be 'coarse', 'fine' or a pitch in mm such as 1.25")
    if not any(abs(value - p) < 1e-6 for p in (coarse, *fine)):
        listed = ', '.join(f'{p:.4g}' for p in (coarse, *fine))
        raise ValueError(f'{key} is not made with a pitch of {value:g} mm ({'ISO 261' if family == 'M' else 'the standard'} lists {listed})')
    return next(p for p in (coarse, *fine) if abs(value - p) < 1e-6)


def thread_spec(size, pitch='coarse', cls=None, internal=False):
    """The thread's numbers in millimetres: size, designation, P, d (major), d2 (pitch), d3 (external minor), D1 (internal minor), tap drill, stress area, and the
    family's profile (flank half angle, taper). Metric, Unified inch and pipe threads (G, R, NPT) are all read here."""
    key, family, d, coarse, fine = _lookup(size)
    p = pitch_of(key, pitch)
    info = FAMILIES[family]
    allowed = info['internal' if internal else 'external']
    default = info['defaults'][1 if internal else 0]
    if cls in ('6g', '6H') and family != 'M':
        cls = None   # the metric defaults of the tolerance input mean "not chosen" for another family
    cls = cls or default
    if cls not in allowed:
        raise ValueError(f"tolerance class for an {'internal' if internal else 'external'} {info['name']} thread must be one of: {', '.join(allowed)}")
    if family == 'M':
        shift = {'g': -(15 + 11 * p), 'h': 0.0, 'e': -(50 + 11 * p), 'H': 0.0, 'G': 15 + 11 * p}[cls[-1]] / 1000
    elif family == 'UN':
        inch = p / 25.4
        td2 = 0.0015 * (d / 25.4) ** (1 / 3) + 0.0015 * math.sqrt(9 * inch) + 0.015 * inch ** (2 / 3)   # pitch diameter tolerance of class 2A, inches
        shift = 0.0 if internal or cls[0] == '3' else -0.3 * td2 * 25.4
    else:
        shift = 0.0
    if family in ('M', 'UN'):
        d2, d3, d1 = d - 0.6495 * p, d - 1.22687 * p, d - 1.08253 * p
    elif family == 'NPT':
        d2, d3, d1 = d - 0.8 * p, d - 1.6 * p, d - 1.6 * p
    else:
        d2, d3, d1 = d - 0.640327 * p, d - 1.280654 * p, d - 1.280654 * p
    coarse_choice = abs(p - coarse) < 1e-6
    tpi = 25.4 / p
    if family == 'M':
        designation = f'{key}' + ('' if coarse_choice else f'x{p:g}') + f'-{cls}'
    elif family == 'UN':
        designation = f'{key}-{tpi:g} {"UNC" if coarse_choice else "UNF"}-{cls}'
    elif family == 'G':
        designation = f'{key}' + (f'-{cls}' if not internal else '')
    elif family == 'R':
        designation = key
    else:
        designation = f'{key}-{tpi:g}'
    stress = math.pi / 4 * ((d2 + d3) / 2) ** 2
    tap = round(d - p, 2) if family in ('M', 'UN') else round(d1, 2)
    if family == 'M' and coarse_choice:      # one drill for a size: the Hole wizard's table, when it has the size (audit TR-076: 6.65, 6.75 and 6.8 for M8)
        from mtstudio.kernel.geometry_hardware import HOLES
        tap = HOLES[key][2] if key in HOLES and abs(HOLES[key][1] - p) < 1e-9 else tap
    return {'size': key, 'family': family, 'pitch': p, 'tpi': tpi, 'major': d + shift, 'nominal': d, 'pitchDiameter': d2 + shift, 'minorExternal': d3 + shift, 'minorInternal': d1,
            'tapDrill': tap, 'stressArea': stress, 'designation': designation, 'class': cls, 'shift': shift, 'halfAngle': info['angle'], 'taper': info['taper'],
            'standard': info['standard']}


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    if n <= 1e-12:
        raise ValueError('The axis needs two different points')
    return [c / n for c in v]


def _placement(origin, axis):
    """A transformation carrying a shape built along +Z from the origin onto `axis` from `origin`."""
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.sketch import plane_basis
    u, v, n = plane_basis(list(axis))
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)), gp_Ax3())
    return trsf


def _place(shape, origin, axis):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    return moved_shape(shape, _placement(origin, _unit(axis)))


def helical_ridge(r_in, r_out, pitch, length, hand='right', crest=0.125, phase=0.0, flank=30.0):
    """The helical ridge of the basic profile, from z = 0 to `length` along +Z: flat crest of `crest` x P at r_out, flanks at 30 degrees, rooted at r_in (inside
    the core so it fuses). It runs between the planes z = 0 and z = length with a radial end face at each end, so no boolean trim is needed. Built the
    robust way: four helical edges (one per profile corner) joined by ruled faces and two planar end caps, sewn into a solid."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepFill import BRepFill
    from OCP.BRepLib import BRepLib
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.Geom2d import Geom2d_Line
    from OCP.gp import gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    height = r_out - r_in
    half_out = crest * pitch / 2
    half_in = half_out + math.tan(math.radians(flank)) * height
    if half_in >= pitch / 2:
        raise ValueError('The thread is too deep for its pitch (the turns would overlap)')
    sign = 1.0 if hand == 'right' else -1.0
    z_start, z_end = half_in + 1e-6 * pitch, length - half_in - 1e-6 * pitch
    if z_end - z_start < pitch:
        raise ValueError(f'A thread needs at least one pitch ({pitch * 1000:g} mm) of length beyond its runout: the part is too short')
    turns = (z_end - z_start) / pitch
    corners = [(r_in, -half_in), (r_out, -half_out), (r_out, half_out), (r_in, half_in)]
    edges = []
    for radius, dz in corners:
        surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), radius)
        edge = BRepBuilderAPI_MakeEdge(Geom2d_Line(gp_Pnt2d(0, z_start + dz), gp_Dir2d(sign * 2 * math.pi, pitch)), surface, 0.0, turns * math.hypot(2 * math.pi, pitch)).Edge()
        BRepLib.BuildCurves3d_s(edge)
        edges.append(edge)
    from mtstudio.kernel.kernel_options import SEWING_FINE, sewing as new_sewing
    sewing = new_sewing(SEWING_FINE)
    for k in range(4):
        sewing.Add(BRepFill.Face_s(edges[k], edges[(k + 1) % 4]))
    for angle, z in ((0.0, z_start), (sign * 2 * math.pi * turns, z_end)):
        polygon = BRepBuilderAPI_MakePolygon()
        for radius, dz in corners:
            polygon.Add(gp_Pnt(radius * math.cos(angle), radius * math.sin(angle), z + dz))
        polygon.Close()
        sewing.Add(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face())
    sewing.Perform()
    shell = TopoDS.Shell(TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL).Current())
    solid = BRepBuilderAPI_MakeSolid(shell).Solid()
    BRepLib.OrientClosedSolid_s(solid)
    return solid


PHASES = (0.0, 0.137, 0.31, 0.47)
SHORTER = (0.0, 0.11, 0.23)     # pitches off the end of the ridge, tried when no phase gives a sound solid


def _sound(shape):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    return not shape.IsNull() and TopExp_Explorer(shape, TopAbs_SOLID).More() and BRepCheck_Analyzer(shape).IsValid()


def with_ridge(core, r_in, r_out, pitch, length, hand, mode, flank=30.0):
    """The core joined to (mode 'union') or cut by (mode 'difference') the helical ridge. A turn of the helix that lands exactly on a cut plane can make
    Open CASCADE's boolean fail, so the helix is started at a slightly different phase, and then ended a little earlier (never later: a rod's ridge would stand out of its end),
    until the result is a sound solid."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    last = None
    for less, phase in ((less, phase) for less in SHORTER for phase in PHASES):
        try:
            result = _boolean_shape(mode, core, helical_ridge(r_in, r_out, pitch, length - less * pitch, hand, phase=phase, flank=flank))
        except ValueError as error:
            last = error
            continue
        if _sound(result):
            return result
    raise ValueError('The helical thread could not be joined to its core (' + str(last or 'the result was not a sound solid') + '): try another length or cosmetic detail')


def threaded_rod(raw):
    """A threaded rod along an axis line: core at the minor diameter plus the helical ridge (modeled), or a plain rod at the minor diameter (cosmetic)."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
    spec = thread_spec(raw['size'], raw.get('pitch', 'coarse'), raw.get('tolerance') or None)
    length = _num(raw['length'], 'length', positive=True)
    detail = str(raw.get('detail') or 'cosmetic').strip().lower()
    hand = str(raw.get('hand') or 'right').strip().lower()
    if detail not in DETAILS:
        raise ValueError(f"detail must be one of: {', '.join(DETAILS)}")
    if hand not in HANDS:
        raise ValueError(f"hand must be one of: {', '.join(HANDS)}")
    if spec['taper'] and detail == 'modeled':
        raise ValueError(f"{spec['size']} is a tapered pipe thread: it is drawn as a cosmetic cone (detail cosmetic); the helix is modeled for parallel threads only")
    start, end = (list(_point(raw['axis']['startPoint'], 'axis start')), list(_point(raw['axis']['endPoint'], 'axis end')))
    axis = _unit([b - a for a, b in zip(start, end)])
    solid = native_solid({'op': 'threaded_rod', 'origin': start, 'axis': axis, 'length': length, 'size': spec['size'], 'pitch': spec['pitch'], 'class': spec['class'],
                          'detail': detail, 'hand': hand})
    solid['properties'] = {'Thread': spec['designation'] + ('' if hand == 'right' else '-LH'), 'Standard': spec['standard'], 'Description': f"Threaded rod {spec['designation']}",
                           'Stock length': f'{length * 1000:g} mm', 'Thread detail': detail}
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def lead_in(shape, r_tip, r_big, length, ends):
    """The shape with a 45 degree chamfer at its end(s) along +Z (from z = 0 to `length`): the radius is r_tip at the face and grows one for one up to r_big,
    so the thread's ridge tapers away to nothing at the tip instead of stopping square. A chamfer that Open CASCADE cannot cut cleanly is skipped."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    depth = r_big - r_tip
    if depth <= 0 or ends == 'none' or 2 * depth >= length:
        return shape
    start = ends in ('both', 'start')
    end = ends in ('both', 'end')
    outline = [(0.0, 0.0), (r_tip if start else r_big, 0.0)]
    if start:
        outline.append((r_big, depth))
    if end:
        outline.append((r_big, length - depth))
    outline += [(r_tip if end else r_big, length), (0.0, length)]
    polygon = BRepBuilderAPI_MakePolygon()
    for x, z in outline:
        polygon.Add(gp_Pnt(x, 0, z))
    polygon.Close()
    cutter = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()
    try:
        result = _boolean_shape('intersection', shape, cutter)
    except ValueError:
        return shape
    return result if _sound(result) else shape


def _make_threaded_rod(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    spec = thread_spec(s['size'], s['pitch'], s['class'])
    millimetre = 1000.0
    r_minor = spec['minorExternal'] / 2 / millimetre
    length = s['length']
    if spec['taper']:   # the diameter falls by `taper` per length along the thread, from the start
        core = BRepPrimAPI_MakeCone(r_minor, r_minor - length * spec['taper'] / 2, length).Shape()
    else:
        core = BRepPrimAPI_MakeCylinder(r_minor, length).Shape()
    if s['detail'] == 'modeled':
        core = with_ridge(core, r_minor - 0.05 * spec['pitch'] / millimetre, spec['major'] / 2 / millimetre, spec['pitch'] / millimetre, length, s['hand'], 'union', spec['halfAngle'])
        core = lead_in(core, r_minor - 0.1 * spec['pitch'] / millimetre, spec['major'] / 2 / millimetre + 0.0001, length, s.get('chamfer', 'both'))
    return _place(_single_solid(core, 'threaded rod'), s['origin'], s['axis'])


def _tapped_plan(raw, solid_spec):
    """Everything about one tapped hole that does not need the solid built: its build spec, the note for the Holes property and the record it leaves."""
    from mtstudio.kernel.geometry_kernel import _num, facing_key, picked_point
    at = picked_point(raw['at'])
    spec = thread_spec(raw['size'], raw.get('pitch', 'coarse'), raw.get('tolerance') or None, internal=True)
    depth = _num(raw.get('depth', 0.0), 'depth', nonnegative=True)
    detail = str(raw.get('detail') or 'cosmetic').strip().lower()
    hand = str(raw.get('hand') or 'right').strip().lower()
    if detail not in DETAILS:
        raise ValueError(f"detail must be one of: {', '.join(DETAILS)}")
    if hand not in HANDS:
        raise ValueError(f"hand must be one of: {', '.join(HANDS)}")
    if spec['taper'] and detail == 'modeled':
        raise ValueError(f"{spec['size']} is a tapered pipe thread: it is drawn as a cosmetic cone (detail cosmetic); the helix is modeled for parallel threads only")
    from mtstudio.kernel.geometry_hardware import _drill_point, _spot_angle
    point = _drill_point(raw.get('point'))
    spot = _spot_angle(raw.get('spot'))
    build = {'op': 'tapped_hole', 'solid': solid_spec, 'at': list(at), **facing_key(at), 'size': spec['size'], 'pitch': spec['pitch'], 'class': spec['class'],
             'depth': depth, 'detail': detail, 'hand': hand, 'point': point}
    note = f"{spec['designation']} tapped (drill {spec['tapDrill']:g})" + (' through' if not depth else f', {depth * 1000:g} deep') + ('' if hand == 'right' else ' left-hand')
    from mtstudio.kernel.geometry_holes import build_operations
    # the hole is modelled at the thread's own bore (its minor diameter, which the thread stands on); the note and the shop's drill are the tap drill of the table
    record = dict(kind='tapped', size=spec['designation'], fit='', diameter=spec['minorInternal'] / 1000, depth=depth, nominal=spec['nominal'] / 1000, thread=spec['designation'], cbore=None, csink=None,
                  point=point, operations=build_operations('tapped', spec['tapDrill'] / 1000, spec['nominal'] / 1000, '', depth, spec['designation'], None, None, point, spec['pitch'] / 1000, spot))
    return {'build': build, 'note': note, 'record': record, 'bore': spec['minorInternal'] / 1000}


def _tapped_finish(result, plan):
    """Put one planned tapped hole on a result solid: the Holes note, the hole record and, for a through hole in a sheet, the cut carried through the bends."""
    from mtstudio.kernel.geometry_hardware import _hole_axis
    from mtstudio.kernel.geometry_holes import add_record
    build = plan['build']
    properties = dict(result.get('properties') or {})
    properties['Holes'] = '; '.join(filter(None, [properties.get('Holes'), plan['note']]))
    result['properties'] = properties
    add_record(result, build['solid'], build['at'], facing=build.get('facing'), **plan['record'])
    sheet = result.get('sheet')
    if isinstance(sheet, dict) and not build['depth']:
        tool = _hole_axis({'solid': build['solid'], 'at': build['at'], 'facing': build.get('facing'), 'size': 'M6', 'kind': 'tapped', 'fit': 'normal', 'diameter': plan['bore']}, result)
        if tool:
            result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), {**tool, 'after': len(sheet['bends'])}]}
    return result


def tapped_hole(raw):
    """A threaded hole in the face nearest `at`, along its normal into the material: the bore at the thread's internal minor diameter, plus (modeled) the helical
    groove out to the major diameter. depth 0 goes through. The part's Holes property records the thread, and a through hole in a sheet is carried through its
    bends in the flat pattern."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid = raw['solid']
    plan = _tapped_plan(raw, spec_of(solid))
    return _tapped_finish(_carry(native_solid(plan['build']), solid), plan)


def _tapped_tool(base, s):
    """The tool that cuts one tapped hole (the bore, and for a modeled thread the helical groove), placed on the face of `base` nearest the hole's point."""
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_hardware import _hole_start, _reach
    from mtstudio.kernel.geometry_kernel import _single_solid
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
    face, normal = _end_face(base, s['at'], s.get('facing'))
    start = _hole_start(face, normal, s['at'])
    spec = thread_spec(s['size'], s['pitch'], s['class'], internal=True)
    depth = s['depth'] or _reach(base)
    millimetre = 1000.0
    r_minor, r_major, pitch = spec['minorInternal'] / 2 / millimetre, spec['major'] / 2 / millimetre, spec['pitch'] / millimetre
    margin = max(0.0005, 0.02 * min(depth, 0.05))
    if spec['taper']:   # the bore narrows along the hole by `taper` of its length (a tapered pipe thread's tap drill)
        tool = BRepPrimAPI_MakeCone(r_minor + margin * spec['taper'] / 2, r_minor - depth * spec['taper'] / 2, depth + margin).Shape()
    else:
        tool = BRepPrimAPI_MakeCylinder(r_minor, depth + margin).Shape()
    if s['detail'] == 'modeled':
        tool = with_ridge(tool, r_minor - 0.05 * pitch, r_major, pitch, depth, s['hand'], 'union', spec['halfAngle'])
    if s.get('point') and s['depth']:   # a blind tapped hole is drilled with a point: the cone on the end of the bore
        from mtstudio.kernel.geometry_kernel import _boolean_shape as _fuse
        reach = depth + margin
        tip = r_minor / math.tan(math.radians(s['point']) / 2)
        cone = BRepPrimAPI_MakeCone(r_minor, 1e-7, tip).Shape()
        from OCP.gp import gp_Trsf, gp_Vec
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(0, 0, reach))
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        tool = _fuse('union', tool, moved_shape(cone, move))
    down = [-c for c in normal]
    top = [a + margin * c for a, c in zip(start, normal)]
    return _place(_single_solid(tool, 'tapped hole tool'), top, down)


def _make_tapped_hole(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    return _single_solid(_boolean_shape('difference', base, _tapped_tool(base, s)), 'Tapped hole')


def _make_tapped_series(s):
    """Every tapped hole of a series cut in one boolean, the tools found against the original solid."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    base = build_shape(s['solid'])
    tools = list_of_shape()
    for sub in s['holes']:
        tools.Append(_tapped_tool(base, {**sub, 'solid': s['solid']}))
    arguments = list_of_shape()
    arguments.Append(base)
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(arguments)
    cut.SetTools(tools)
    cut.Build()
    if not cut.IsDone():
        raise ValueError('The tapped holes could not be cut: they may overlap the edge of the part')
    return _single_solid(cut.Shape(), 'Tapped hole series')


def thread_table():
    """CSV of the thread series: ISO 261 metric, Unified inch (UNC/UNF) and pipe (G, R, NPT), every size and listed pitch with the diameters, tap drill and stress area (millimetres), the default classes."""
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['size', 'series', 'pitch_mm', 'designation', 'major_6g_mm', 'pitch_diameter_6g_mm', 'minor_external_6g_mm', 'minor_internal_6H_mm', 'tap_drill_mm', 'stress_area_mm2',
                     'family', 'tpi', 'taper'])
    for size in (*SIZES, *INCH_SIZES, *PIPE_SIZES):
        key, family, diameter, coarse, fine = _lookup(size)
        for series, pitch in [('coarse', coarse), *[('fine', p) for p in fine]]:
            external, internal = thread_spec(size, pitch), thread_spec(size, pitch, internal=True)
            writer.writerow([key, series if family in ('M', 'UN') else 'pipe', f'{pitch:.4g}' if family != 'M' else f'{pitch:g}', external['designation'], f"{external['major']:.4f}", f"{external['pitchDiameter']:.4f}",
                             f"{external['minorExternal']:.4f}", f"{internal['minorInternal']:.4f}", f"{internal['tapDrill']:.2f}", f"{external['stressArea']:.2f}",
                             FAMILIES[family]['name'], f"{external['tpi']:g}", f"1:{round(1 / external['taper'])}" if external['taper'] else ''])
    return out.getvalue().encode('utf-8')


def tapped_hole_series(raw):
    """The same threaded hole at every point of `at`, one after the other in the solid, as one module."""
    from mtstudio.kernel.geometry_hardware import _points
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid, points = raw['solid'], _points(raw)
    if len(points) == 1:
        return tapped_hole({**raw, 'at': points[0]})
    base = spec_of(solid)
    plans = [_tapped_plan({**raw, 'at': point}, base) for point in points]
    result = _carry(native_solid({'op': 'tapped_series', 'solid': base, 'holes': [{k: v for k, v in plan['build'].items() if k not in ('op', 'solid')} for plan in plans]}), solid)
    for plan in plans:
        _tapped_finish(result, plan)
    return result
