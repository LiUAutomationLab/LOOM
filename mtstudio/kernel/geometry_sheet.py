"""Sheet metal: a solid that knows it is a sheet.

A sheet is an ordinary Solid with a `sheet` record beside its mesh (as a material is): the rules every feature
on it shares (thickness, inside bend radius, K-factor), the base slab it started from and one record per bend.
Booleans, holes and transforms carry the record (transforms move it too), so features chain:
Base flange -> Edge flange -> Hem -> Unfold.

An edge is named by a point near it, as FilletEdges does, so the choice follows the parameters. The face the
edge lies on decides the direction: a flange bends toward the side of that face's outward normal.

Bend geometry, for a bend on edge E (start point), along d, with the picked face's outward normal n and the
sheet's end face outward normal o (the material lies at -o and -n of the edge): the bend centre line is
E + r n; the inside arc (radius r) starts at E, the outside arc (radius r + t) at E - t n; after turning by
angle a the flange runs a length L along f = cos a o + sin a n. Flat, the bend takes a + its neutral line,
a (r + k t), and the flange its length L, both along o from E.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE


# ---------------------------------------------------------------- small vector helpers
def _add(*vectors):
    return [sum(c) for c in zip(*vectors)]


def _mul(k, v):
    return [k * c for c in v]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(v, what='direction'):
    length = math.sqrt(_dot(v, v))
    if length <= TOLERANCE:
        raise ValueError(f'{what} needs a nonzero vector')
    return [c / length for c in v]


# ---------------------------------------------------------------- rules and bend methods
# name: (material, thickness mm, inside bend radius mm, K-factor). Typical shop values: radius equal to the thickness, K-factor by material.
SHEET_RULES = {
    'Mild steel 1.0 mm': ('Steel', 1.0, 1.0, 0.44), 'Mild steel 1.5 mm': ('Steel', 1.5, 1.5, 0.44), 'Mild steel 2.0 mm': ('Steel', 2.0, 2.0, 0.44),
    'Mild steel 3.0 mm': ('Steel', 3.0, 3.0, 0.44), 'Mild steel 4.0 mm': ('Steel', 4.0, 4.0, 0.44), 'Mild steel 6.0 mm': ('Steel', 6.0, 6.0, 0.44),
    'Stainless 1.0 mm': ('Stainless Steel', 1.0, 1.0, 0.45), 'Stainless 1.5 mm': ('Stainless Steel', 1.5, 1.5, 0.45), 'Stainless 2.0 mm': ('Stainless Steel', 2.0, 2.0, 0.45),
    'Stainless 3.0 mm': ('Stainless Steel', 3.0, 3.0, 0.45),
    'Aluminium 1.0 mm': ('Aluminium 6061', 1.0, 1.0, 0.40), 'Aluminium 1.5 mm': ('Aluminium 6061', 1.5, 1.5, 0.40), 'Aluminium 2.0 mm': ('Aluminium 6061', 2.0, 2.0, 0.40),
    'Aluminium 3.0 mm': ('Aluminium 6061', 3.0, 3.0, 0.40),
    # gauge rows (audit SM-007, 2026-12-08): Manufacturers' Standard Gauge thicknesses; the pack also lists each one's gauge and the radii its tools bend
    'Mild steel 18 ga': ('Steel', 1.214, 1.6, 0.44), 'Mild steel 16 ga': ('Steel', 1.519, 1.6, 0.44), 'Mild steel 14 ga': ('Steel', 1.897, 2.4, 0.44),
    'Mild steel 12 ga': ('Steel', 2.657, 3.2, 0.44), 'Mild steel 10 ga': ('Steel', 3.416, 4.8, 0.44),
}
BEND_METHODS = ('k-factor', 'allowance', 'deduction', 'table')


def sheet_rules():
    """The named rules: the sheet_rules spec pack (Standard Library/Specs, plus the User Library's own, which Sheet > Rules > Sheet metal rules edits)
    as {name: (material, thickness mm, inside bend radius mm, K-factor)}; SHEET_RULES when the pack is missing."""
    from mtstudio.kernel.geometry_specs import optional_pack
    pack = optional_pack('sheet_rules.json')
    if not pack:
        return dict(SHEET_RULES)
    return {name: (str(row['material']), float(row['thickness']), float(row['bendRadius']), float(row['kFactor'])) for name, row in pack.items()}


def min_bend_ratio(rule):
    """The smallest inside bend radius over the thickness a named rule allows (its minBendRatio in the sheet_rules pack); 1.0, the press-brake rule of
    thumb, when the part has no rule or the rule does not say (audit SM-002: Sheet check read 1.0 whatever the rule said)."""
    from mtstudio.kernel.geometry_specs import optional_pack
    row = (optional_pack('sheet_rules.json') or {}).get(str(rule or '')) or {}
    try:
        ratio = float(row.get('minBendRatio', 1.0))
    except (TypeError, ValueError):
        return 1.0
    return ratio if ratio > 0 else 1.0


def bend_allowance(bend):
    """The length of the flat strip a bend takes: the angle times the neutral radius (r + K t), or, when the sheet gives a bend allowance or deduction for a
    90 degree bend, that value scaled by the angle (a deduction is turned into the allowance 2 (r + t) - deduction first). A bend with a bend table
    (audit SM-001: the part's, or its own feature's bendTable) takes the table's measured value for its thickness, radius and angle instead."""
    if bend.get('table'):
        from mtstudio.kernel.geometry_bend_table import allowance
        return allowance(bend['table'], bend['thickness'], bend['radius'], bend['angle'])
    if bend.get('allow90') is not None:
        return bend['allow90'] * bend['angle'] / (math.pi / 2)
    return bend['angle'] * (bend['radius'] + bend['k'] * bend['thickness'])


# ---------------------------------------------------------------- the record
def sheet_of(solid):
    sheet = solid.get('sheet') if isinstance(solid, dict) else None
    if not sheet:
        raise ValueError('This solid is not a sheet-metal part: start from a Base flange (Sheet Metal > Base flange)')
    return sheet


def base(raw):
    """Base flange: a closed profile on a plane, thickened along the plane normal, that becomes a sheet."""
    from mtstudio.kernel.geometry_kernel import _num, sketch_extrude
    from mtstudio.kernel.geometry_extrusion import extrude_polygon
    rule = str(raw.get('rule') or '').strip()
    if rule:   # a named rule sets the thickness, radius and K-factor (and the material)
        named = sheet_rules()
        if rule not in named:
            raise ValueError(f"No sheet rule called {rule!r}. Rules: {', '.join(named)}")
        material, thickness_mm, radius_mm, k_value = named[rule]
        raw = {**raw, 'thickness': thickness_mm / 1000, 'bendRadius': radius_mm / 1000, 'kFactor': k_value, 'material': material}
    t = _num(raw['thickness'], 'thickness', positive=True)
    r = _num(raw['bendRadius'], 'bendRadius', positive=True)
    k = _num(raw['kFactor'], 'kFactor', nonnegative=True)
    method = str(raw.get('bendMethod') or 'k-factor').strip().lower()
    if method not in BEND_METHODS:
        raise ValueError(f"bendMethod must be one of: {', '.join(BEND_METHODS)}")
    value = _num(raw.get('bendValue', 0.0), 'bendValue', nonnegative=True)
    allow90, table = None, ''
    if method == 'table':      # a shop's bend table (audit SM-001): checked here, so a table that does not cover this sheet fails at the base flange
        from mtstudio.kernel.geometry_bend_table import allowance
        table = str(raw.get('bendTable') or '').strip()
        allowance(table, t, r, math.pi / 2)
    if method == 'allowance':
        allow90 = value
    elif method == 'deduction':
        allow90 = 2 * (r + t) - value
    if allow90 is not None and allow90 <= 0:
        raise ValueError('The bend value leaves no allowance: an allowance must be above 0, a deduction below 2 x (radius + thickness)')
    if k > 1:
        raise ValueError('kFactor is the neutral line position as a fraction of the thickness: 0 to 1 (0.44 is typical for steel)')
    plane, profile = raw['plane'], raw['profile']
    if 'loops' in profile:
        solid = sketch_extrude(profile, plane, t)
    else:
        solid = extrude_polygon(profile, plane, t)
    origin = [float(c) for c in plane['origin']]
    normal = _unit([float(c) for c in plane['normal']], 'Base flange plane')
    solid['sheet'] = {'thickness': t, 'radius': r, 'k': k, 'origin': origin, 'normal': normal, 'bends': [], 'allow90': allow90, 'rule': rule}
    if table:
        solid['sheet']['table'] = table
    if rule:
        from mtstudio.kernel.geometry_specs import optional_pack
        settings = optional_pack('sheet_rules.json').get(rule, {})
        solid['sheet']['ruleOptions'] = {key: settings[key] for key in ('reliefWidth', 'reliefDepth', 'cornerReliefSize',
            'cornerReliefShape', 'hemGap', 'flangeGap', 'angleDisplay', 'gauge', 'radii', 'minFlangeRatio', 'holeBendRatio', 'minHoleRatio') if key in settings}
    material = str(raw.get('material') or '').strip() if rule else ''
    if material:
        from mtstudio.kernel.geometry_kernel import op_assign_material
        solid = op_assign_material({'solid': solid, 'material': material})
    return solid


# ---------------------------------------------------------------- naming an edge by a point
def _vertex_points(shape):
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    points, explorer = [], TopExp_Explorer(shape, TopAbs_VERTEX)
    while explorer.More():
        vertex = getattr(TopoDS, 'Vertex_s', None) or TopoDS.Vertex
        p = BRep_Tool.Pnt_s(vertex(explorer.Current()))
        points.append((p.X(), p.Y(), p.Z()))
        explorer.Next()
    return points


def _faces_of_edge(shape, edge):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _unique_faces
    faces = []
    for face in _unique_faces(shape):
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            if explorer.Current().IsSame(edge):
                faces.append(face)
                break
            explorer.Next()
    return faces


def edge_frame(shape, point, thickness, facing=None):
    """The straight sheet edge nearest a point, as (start, end, d, o, n): o is the outward normal of the thin end face,
    n the outward normal of the broad face the flange bends toward. `facing`: the direction the edge ran where it was picked (a pick made
    in the 3D view carries it): at a corner it names the one of the edges that meet there which runs that way."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_edges, _unique_edges
    straight = [edge for edge in _unique_edges(shape) if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line]
    found = _nearest_edges(shape, straight, [point], [facing] if facing else None)
    if len(found) != 1:
        where = ', '.join(f'{c * 1000:g}' for c in point)
        raise ValueError(f'The point ({where}) mm is at a corner where {len(found)} edges meet: put it along the edge, away from its ends')
    edge = found[0]
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
    start, end = [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]
    d = _unit(_sub(end, start), 'Edge')
    middle = _mul(0.5, _add(start, end))
    sides = []
    for face in _faces_of_edge(shape, edge):
        normal = _face_normal(face)
        if normal is None:
            continue
        across = [d[1] * normal[2] - d[2] * normal[1], d[2] * normal[0] - d[0] * normal[2], d[0] * normal[1] - d[1] * normal[0]]
        extent = max(abs(_dot(_sub(p, middle), across)) for p in _vertex_points(face))
        sides.append((abs(extent - thickness), extent, list(normal)))
    if len(sides) != 2:
        raise ValueError('A flange needs a straight edge between two flat faces of the sheet')
    sides.sort()
    gap, _, o = sides[0]
    n = sides[1][2]
    if gap > 1e-6 + 1e-3 * thickness:
        # The face's whole width is measured from all its corners, so an end face that is no longer a strip (an L after a flange, an S
        # after a jog) looks too wide even where it is one thickness wide at this edge. Measure it there instead (create bench complex
        # tier, 2026-11-27: a flange after a jog, or a jog after a flange, was refused).
        thin = [side for side, face in zip(sides_faces(shape, edge, d), _faces_of_edge(shape, edge)) if _thin_at(face, middle, side, thickness)]
        if len(thin) != 1:
            raise ValueError(f'That edge is not on the edge of the sheet: neither face beside it is {thickness * 1000:g} mm wide (the sheet thickness)')
        o = thin[0][1]
        n = next(normal for _, normal in sides_faces(shape, edge, d) if normal != o)
    return start, end, d, o, n


def sides_faces(shape, edge, d):
    """For each flat face beside an edge: (the direction across the face from the edge, the face's outward normal)."""
    from mtstudio.kernel.geometry_kernel import _face_normal
    out = []
    for face in _faces_of_edge(shape, edge):
        normal = _face_normal(face)
        if normal is not None:
            out.append(([d[1] * normal[2] - d[2] * normal[1], d[2] * normal[0] - d[0] * normal[2], d[0] * normal[1] - d[1] * normal[0]], list(normal)))
    return out


def _thin_at(face, middle, side, thickness) -> bool:
    """Whether a face is one sheet thickness wide at a point of its edge: half a thickness into the face is on it, a little more than a
    thickness is not."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt
    across = side[0]

    def on(distance):
        p = _add(middle, _mul(distance, across))
        return BRepClass_FaceClassifier(face, gp_Pnt(*p), 1e-7).State() in (TopAbs_IN, TopAbs_ON)
    margin = max(0.05 * thickness, 1e-5)
    for sign in (1, -1):
        if on(sign * 0.5 * thickness):
            return not on(sign * (thickness + margin))
    return False


# ---------------------------------------------------------------- bends
def _bend_points(bend):
    """Inside start E, centre C, flange direction f, and the inside and outside points where the bend ends."""
    E, d, o, n = bend['start'], bend['d'], bend['o'], bend['n']
    r, t, a = bend['radius'], bend['thickness'], bend['angle']
    C = _add(E, _mul(r, n))
    f = _add(_mul(math.cos(a), o), _mul(math.sin(a), n))
    inner = _add(C, _mul(r, _add(_mul(math.sin(a), o), _mul(-math.cos(a), n))))
    outer = _add(C, _mul(r + t, _add(_mul(math.sin(a), o), _mul(-math.cos(a), n))))
    return C, f, inner, outer


def make_bend(s):
    """Open CASCADE solid of one bend and its flange: the section (two arcs and the flange) swept along the edge."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt, gp_Vec
    E, o, n = s['start'], s['o'], s['n']
    r, t, a, L = s['radius'], s['thickness'], s['angle'], s['length']
    C, f, inner, outer = _bend_points(s)

    def on_arc(radius, phi):
        return gp_Pnt(*_add(C, _mul(radius, _add(_mul(math.sin(phi), o), _mul(-math.cos(phi), n)))))

    def seg(p, q):
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*p), gp_Pnt(*q)).Edge()

    def arc(radius, phi_from, phi_to):
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(on_arc(radius, phi_from), on_arc(radius, (phi_from + phi_to) / 2),
                                                          on_arc(radius, phi_to)).Value()).Edge()
    outer_start = _add(E, _mul(-t, n))
    wire = BRepBuilderAPI_MakeWire()
    for edge in (arc(r, 0.0, a), seg(inner, _add(inner, _mul(L, f))), seg(_add(inner, _mul(L, f)), _add(outer, _mul(L, f))),
                 seg(_add(outer, _mul(L, f)), outer), arc(r + t, a, 0.0), seg(outer_start, E)):
        wire.Add(edge)
    if not wire.IsDone():
        raise ValueError('The bend section could not be closed')
    face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(*_mul(s['width'], s['d']))).Shape()


def _panel_of(sheet, point):
    """Which panel a point on the sheet lies on: the index of a flange, or -1 for the base."""
    t = sheet['thickness']
    tolerance = 1e-6 + 1e-3 * t
    for index in range(len(sheet['bends']) - 1, -1, -1):
        bend = sheet['bends'][index]
        _, f, inner, _ = _bend_points(bend)
        a = bend['angle']
        n_c = _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))
        rel = _sub(point, inner)
        s, w, u = _dot(rel, f), _dot(rel, bend['d']), -_dot(rel, n_c)
        if -tolerance <= s <= bend['length'] + tolerance and -tolerance <= w <= bend['width'] + tolerance and -tolerance <= u <= t + tolerance:
            return index
    height = _dot(_sub(point, sheet['origin']), sheet['normal'])
    if -tolerance <= height <= t + tolerance:
        return -1
    raise ValueError('That edge is on a bend, not on the base or a flat flange: pick an edge of a flat part of the sheet')


RELIEFS = ('rectangular', 'round', 'obround', 'tear', 'none')      # obround: SolidWorks' name for the round-ended notch (audit SM-018); it is cut as round
CORNERS = ('open', 'closed', 'welded')      # welded: closed with no gap, the two mitred flanges one piece
LENGTH_FROM = ('bend end', 'outer', 'inner', 'tangent')
POSITIONS = ('bend outside', 'material inside', 'material outside')
TEAR_WIDTH = 0.0001     # a tear relief: a slit 0.1 mm wide, as a rip


def _choice(raw, key, options, default):
    value = str(raw.get(key) or default).strip().lower()
    if value not in options:
        raise ValueError(f"{key} must be one of: {', '.join(options)}")
    return value


def _relief_cuts(bend, ends, kind, width, depth):
    """Specs of the relief notches cut into the sheet beside the ends of a bend that stops short of its edge:
    `width` along the edge, `depth` back into the sheet from the edge, through the thickness."""
    t, d, o, n = bend['thickness'], bend['d'], bend['o'], bend['n']
    margin = 0.01 * t
    cuts = []
    for end in ends:
        at = bend['start'] if end == 'start' else _add(bend['start'], _mul(bend['width'], d))
        side = -1.0 if end == 'start' else 1.0          # the notch lies outside the flange, beyond this end
        near = _add(at, _mul(side * width / 2, d))      # middle of the notch, on the edge
        straight = depth - width / 2 if kind == 'round' else depth
        corner = _add(at, _mul(min(0.0, side) * width, d), _mul(-straight, o), _mul(margin, n))
        cuts.append({'op': 'sheet_strip', 'corner': corner, 'width': _mul(width, d), 'length': _mul(straight + margin, o),
                     'thickness': _mul(-(t + 2 * margin), n)})
        if kind == 'round':
            centre = _add(near, _mul(-straight, o))
            cuts.append({'op': 'cylinder', 'start': _add(centre, _mul(margin, n)), 'end': _add(centre, _mul(-(t + margin), n)), 'radius': width / 2})
    return cuts


def _closed_corners(frames, gap, tolerance):
    """Where two of the picked edges meet at a corner, each flange is lengthened past the corner and cut on the plane
    that bisects the two, leaving `gap` between them. Returns, per edge, {'start'|'end': (extension, cut plane, record)}."""
    found = [{} for _ in frames]
    for i, first in enumerate(frames):
        for j in range(i + 1, len(frames)):
            second = frames[j]
            for end_i, point_i in (('start', first[0]), ('end', first[1])):
                for end_j, point_j in (('start', second[0]), ('end', second[1])):
                    if math.dist(point_i, point_j) > tolerance:
                        continue
                    along_i = first[2] if end_i == 'start' else _mul(-1, first[2])    # from the corner along each edge
                    along_j = second[2] if end_j == 'start' else _mul(-1, second[2])
                    angle = math.acos(max(-1.0, min(1.0, _dot(along_i, along_j))))
                    if angle < math.radians(5) or angle > math.radians(175):
                        continue
                    across = _sub(first[3], second[3])                       # o_i - o_j: normal of the bisecting plane
                    if _dot(across, across) <= 1e-12:
                        continue
                    across = _unit(across)
                    for k, (end, sign) in ((i, (end_i, 1.0)), (j, (end_j, -1.0))):
                        found[k][end] = {'corner': list(point_i), 'normal': _mul(sign, across), 'angle': angle, 'sides': [along_i, along_j]}
    return found


def _corner_relief(meeting, normal, thickness, size, shape):
    start = _add(meeting['corner'], _mul(0.01 * thickness, normal))
    through = _mul(-1.02 * thickness, normal)
    if shape == 'round':
        return {'op': 'cylinder', 'start': start, 'end': _add(start, through), 'radius': size}
    first, second = meeting['sides']
    a, b = _mul(size, first), _mul(size, second)
    if shape == 'tear':
        a = _mul(size, _unit(_add(first, second)))
        b = _mul(min(size, TEAR_WIDTH), _unit(_sub(first, second)))
        start = _add(start, _mul(-0.5, b))
    points = [start, _add(start, a)]
    if shape != 'notch':
        points.append(_add(start, a, b))
    points.append(_add(start, b))
    return {'op': 'extrude', 'coordinates': points, 'vector': through}


def flanges(raw, *, angle=None, radius=None, what='Edge flange', max_angle=math.pi):
    """One flange (or hem) on the sheet edge nearest each `at` point, joined to the sheet. Where the flange stops short
    of its edge a relief is notched into the sheet beside it; where two picked edges meet, `corner` closed runs both
    flanges into a mitred corner."""
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, _point, native_solid, shape_of, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    options = sheet.get('ruleOptions', {})
    if sheet.get('flat'):
        raise ValueError(f'{what} needs the folded sheet, not its flat pattern')
    t = sheet['thickness']
    own_table = str(raw.get('bendTable') or '').strip()
    if own_table:      # checked once here, so a table that does not cover the sheet names the feature that asked for it
        from mtstudio.kernel.geometry_bend_table import rows
        rows(own_table)
    length = _num(raw['length'], 'length', positive=True)
    if angle is None:
        angle = _num(raw['angle'], 'angle')
        if not (TOLERANCE < angle <= max_angle + 1e-9):
            raise ValueError('Flange angle must be more than 0 and at most 180 degrees')
    if radius is None:
        radius = _num(raw.get('bendRadius', 0.0), 'bendRadius', nonnegative=True) or sheet['radius']
    insets = {'start': _num(raw.get('startInset', 0.0), 'startInset', nonnegative=True), 'end': _num(raw.get('endInset', 0.0), 'endInset', nonnegative=True)}
    relief = _choice(raw, 'relief', RELIEFS, 'rectangular')
    if relief == 'obround':
        relief = 'round'
    ratio = None if raw.get('reliefRatio') is None else _num(raw['reliefRatio'], 'reliefRatio', positive=True)
    if ratio is not None and not 0.05 - 1e-9 <= ratio <= 2 + 1e-9:
        raise ValueError('reliefRatio is the relief width over the thickness: 0.05 to 2 (as SolidWorks)')
    # reliefRatio (audit SM-018): the relief is ratio x thickness wide and runs that far past the bend; a width or depth typed in still wins
    relief_width = _num(raw.get('reliefWidth', 0.0), 'reliefWidth', nonnegative=True) or (ratio * t if ratio else 0) or options.get('reliefWidth', 0) / 1000 or (TEAR_WIDTH if relief == 'tear' else t)
    own_k = None if raw.get('kFactor') is None else _num(raw['kFactor'], 'kFactor', nonnegative=True)
    if own_k is not None and own_k > 1:
        raise ValueError('kFactor is the neutral line position as a fraction of the thickness: 0 to 1 (0.44 is typical for steel)')
    measured = _choice(raw, 'lengthFrom', LENGTH_FROM, 'bend end')
    position = _choice(raw, 'position', POSITIONS, 'bend outside')
    flip = bool(raw.get('flip'))
    tapers = [_num(raw.get(key) or 0.0, key, nonnegative=True) for key in ('startTaper', 'endTaper')]      # the flange's sides leaned in: a tapered (trapezoid) flange
    if any(taper >= math.radians(80) for taper in tapers):
        raise ValueError('A flange side can lean in by less than 80 degrees (startTaper, endTaper)')
    outline = flange_outline(raw.get('outline'), t)      # a sketched outline of the flange's flat part: it sets the flange's width, insets and length
    if outline:
        if any(tapers) or insets['start'] or insets['end']:
            raise ValueError('A flange with an outline takes its width and insets from the outline: give startTaper, endTaper, startInset and endInset 0')
        length = outline['height']
    half = math.tan(min(angle, math.pi / 2) / 2)
    if measured != 'bend end':      # the height to the flange's tip from the virtual sharp (or the outer tangent): the flat part is shorter by the set-back
        setback = {'outer': (radius + t) * math.tan(angle / 2) if angle < math.radians(179) else None, 'inner': radius * math.tan(angle / 2) if angle < math.radians(179) else None,
                   'tangent': (radius + t) if angle >= math.pi / 2 else (radius + t) * math.tan(angle / 2)}[measured]
        if setback is None:
            raise ValueError('A bend of nearly 180 degrees has no virtual sharp: measure the length from the bend end or the tangent')
    else:
        setback = 0.0

    def flat_part(given):      # the flat part's length for a length measured from `measured`
        if given - setback <= TOLERANCE:
            raise ValueError(f'A length of {given * 1000:g} mm from the {measured} is used up by the bend ({setback * 1000:g} mm): make it longer')
        return given - setback
    if setback:
        length = flat_part(length)
    shift = {'bend outside': 0.0, 'material inside': (radius + t) * half, 'material outside': radius * half}[position] + _num(raw.get('setBack', 0.0), 'setBack', nonnegative=True)      # setBack: the bend starts that far inside the edge, the sheet cut back to it
    relief_depth = _num(raw.get('reliefDepth', 0.0), 'reliefDepth', nonnegative=True) or (radius + t + ratio * t if ratio else 0) or options.get('reliefDepth', 0) / 1000 or radius + t
    if relief == 'round' and relief_depth < relief_width / 2:
        raise ValueError('A round relief must be at least half its width deep')
    corner = _choice(raw, 'corner', CORNERS, 'open')
    gap = _num(raw['cornerGap'] if raw.get('cornerGap') is not None else options.get('flangeGap', 0.1) / 1000, 'cornerGap', nonnegative=True)
    if corner == 'welded':
        corner, gap = 'closed', 0.0
    points = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if not points:
        raise ValueError(f'{what} needs a point on each edge to flange (at)')
    facings = _facing_of(raw.get('at')) or [None] * len(points)   # the direction a pick in the 3D view carried, per point
    # Audit SM-008 (2026-12-08): a length per edge (lengths, in the order of at) or the flange run up to a vertex (upTo), as SolidWorks
    own_lengths = [_num(value, 'lengths', positive=True) for value in raw.get('lengths') or []]
    up_to = list(_point(raw['upTo'], 'upTo')) if raw.get('upTo') else None
    if own_lengths and len(own_lengths) != len(points):
        raise ValueError(f'lengths gives {len(own_lengths)} lengths for {len(points)} edges: one per point in at, in the same order')
    if own_lengths and up_to:
        raise ValueError('Give lengths or upTo, not both')
    from mtstudio.kernel.geometry_flange_reach import face_reach
    from mtstudio.kernel.geometry_sheet_curved import curved_flange, split_picks
    to_face = face_reach(raw)      # or up to a face of another part (audit TR-049)
    if to_face:
        if own_lengths or up_to or outline or split_picks(shape_of(solid), points, facings, t)[1]:
            raise ValueError('A flange that runs up to a face has straight edges and no lengths, upTo or outline of its own')
    if (own_lengths or up_to) and outline:
        raise ValueError('A flange with an outline takes its length from the outline: leave lengths and upTo empty')
    straight, curved = split_picks(shape_of(solid), points, facings, t)
    if curved and (own_lengths or up_to):
        raise ValueError('lengths and upTo work on straight edges: a flange along a curved edge has one length')
    if curved and (any(tapers) or outline):
        raise ValueError('A flange along a curved edge cannot be tapered or given an outline: give startTaper and endTaper 0 and no outline')
    if outline and (_choice(raw, 'corner', CORNERS, 'open') != 'open' or measured != 'bend end'):
        raise ValueError('A flange with an outline has open corners and its length measured from the bend end (the outline is the flat part)')
    if curved:      # picks on a curved edge (and the straight edges joined to it): the bend section swept along the curve, one flange per chain
        picks = list(raw.get('at') or [])
        for group in curved:
            solid = curved_flange(solid, [picks[i] for i in group], length=length, angle=angle, radius=radius, shift=shift, insets=insets, relief=relief,
                                  relief_width=relief_width, relief_depth=relief_depth, flip=flip, what=what, table=own_table, k=own_k)
        if not straight:
            return solid
        return flanges({**raw, 'sheet': solid, 'at': [picks[i] for i in straight]}, angle=angle if raw.get('angle') is None else None,
                       radius=radius if raw.get('bendRadius') is None else None, what=what, max_angle=max_angle)
    shape, spec = shape_of(solid), spec_of(solid)
    sheet = {**sheet, 'bends': [dict(b) for b in sheet['bends']]}
    cuts = []
    frames = [edge_frame(shape, point, t, way) for point, way in zip(points, facings)]
    if flip:      # bend toward the other broad face: the same edge on the far side of the sheet
        frames = [(_add(start, _mul(-t, n)), _add(end, _mul(-t, n)), d, o, _mul(-1, n)) for start, end, d, o, n in frames]
    if shift > 0:      # the flange set back into the sheet so its outside (material inside) or inside (material outside) is flush with the edge
        margin = 0.01 * t
        for start, end, d, o, n in frames:
            cuts.append({'op': 'sheet_strip', 'corner': _add(start, _mul(-shift, o), _mul(margin, n), _mul(-margin, d)), 'width': _mul(math.dist(start, end) + 2 * margin, d),
                         'length': _mul(shift + margin, o), 'thickness': _mul(-(t + 2 * margin), n)})
        frames = [(_add(start, _mul(-shift, o)), _add(end, _mul(-shift, o)), d, o, n) for start, end, d, o, n in frames]
    relief_size = options.get('cornerReliefSize', 0) / 1000
    meetings = _closed_corners(frames, gap, 1e-6 + 1e-3 * t) if corner == 'closed' or relief_size else [{} for _ in frames]
    closed = meetings if corner == 'closed' else [{} for _ in frames]
    seen_corners = set()
    if relief_size:
        for frame, meeting in zip(frames, meetings):
            for end, item in meeting.items():
                key = tuple(item['corner'])
                if key not in seen_corners and insets[end] <= TOLERANCE:
                    cuts.append(_corner_relief(item, frame[4], t, relief_size, options.get('cornerReliefShape', 'notch')))
                    seen_corners.add(key)
    bends = []
    edge_insets = insets
    edge_lengths = [flat_part(value) for value in own_lengths] if own_lengths else [length] * len(frames)
    if up_to:      # the flat part ends square to the flange where the vertex is: its inside face's tip on the plane through the vertex
        edge_lengths = []
        for number, (start, end, d, o, n) in enumerate(frames, 1):
            _, f, inner, _ = _bend_points({'start': start, 'd': d, 'o': o, 'n': n, 'radius': radius, 'thickness': t, 'angle': angle})
            reach = _dot(_sub(up_to, inner), f)
            if reach <= TOLERANCE:
                raise ValueError(f'The upTo point is not beyond the bend of edge {number}: pick a vertex the flange runs up to')
            edge_lengths.append(reach)
    if to_face:
        edge_lengths = []
        for number, (start, end, d, o, n) in enumerate(frames, 1):
            _, f, *feet = _bend_points({'start': start, 'd': d, 'o': o, 'n': n, 'radius': radius, 'thickness': t, 'angle': angle})
            ends = [_mul(insets['start'], d), _add(_sub(end, start), _mul(-insets['end'], d))]
            edge_lengths.append(to_face(f, [_add(foot, along) for foot in feet for along in ends], number))
    for index, ((start, end, d, o, n), corners) in enumerate(zip(frames, closed)):
        length = edge_lengths[index]
        if outline:      # the outline's foot sets where along the edge the flange starts and ends
            if outline['to'] > math.dist(start, end) + 1e-6:
                raise ValueError(f"The outline runs to {outline['to'] * 1000:g} mm along an edge only {math.dist(start, end) * 1000:g} mm long")
            insets = {'start': outline['from'], 'end': max(math.dist(start, end) - outline['to'], 0.0)}
        corners = {key: value for key, value in corners.items() if insets[key] <= TOLERANCE}   # an inset end stays open
        reach = (radius + t) * 3 + length
        grow = {key: (reach if key in corners else 0.0) for key in ('start', 'end')}
        width = math.dist(start, end) - insets['start'] - insets['end'] + grow['start'] + grow['end']
        if width - grow['start'] - grow['end'] <= TOLERANCE:
            raise ValueError(f"The insets ({insets['start'] * 1000:g} + {insets['end'] * 1000:g} mm) leave nothing of an edge {math.dist(start, end) * 1000:g} mm long")
        bend = {'start': _add(start, _mul(insets['start'] - grow['start'], d)), 'd': d, 'o': o, 'n': n, 'width': width, 'thickness': t,
                'radius': radius, 'angle': angle, 'length': length, 'k': sheet['k'] if own_k is None else own_k, 'allow90': sheet.get('allow90') if own_k is None else None}
        if own_table or (sheet.get('table') and own_k is None):      # the feature's own bend table, else the part's (audit SM-001); a feature's own kFactor (SM-017) is its bend method
            bend['table'] = own_table or sheet['table']
        bend['parent'] = _panel_of(sheet, _mul(0.5, _add(start, end)))
        piece = {'op': 'sheet_bend', **{key: bend[key] for key in ('start', 'd', 'o', 'n', 'width', 'thickness', 'radius', 'angle', 'length')}}
        for side, taper in (('start', tapers[0]), ('end', tapers[1])):      # the flange's side edges leaned in by the taper angle, from where the flat part starts
            if taper > TOLERANCE:
                _, f, inner, _ = _bend_points(bend)
                n_c = _add(_mul(-math.sin(angle), o), _mul(math.cos(angle), n))
                sign = 1.0 if side == 'start' else -1.0
                foot = _add(inner, _mul(grow['start'] if side == 'start' else width - grow['end'], d))      # where that side of the flat part starts
                lean = _add(_mul(math.cos(taper), f), _mul(sign * math.sin(taper), d))
                normal = [lean[1] * n_c[2] - lean[2] * n_c[1], lean[2] * n_c[0] - lean[0] * n_c[2], lean[0] * n_c[1] - lean[1] * n_c[0]]
                if _dot(normal, d) * sign < 0:
                    normal = _mul(-1, normal)
                piece = {'op': 'trim', 'solid': piece, 'origin': foot, 'normal': _unit(normal), 'keep': 'above'}
        if outline:      # the flat part cut to the outline: what lies in its box but outside the outline goes
            piece = {'op': 'boolean', 'kind': 'difference', 'a': piece, 'b': outline_waste(bend, outline)}
        bend['corners'] = []
        for key, item in corners.items():
            piece = {'op': 'trim', 'solid': piece, 'origin': _add(item['corner'], _mul(gap / 2, item['normal'])), 'normal': item['normal'], 'keep': 'above'}
            normal = item['normal']   # kept in the bend's own frame (d, o, n), so it moves with the sheet
            half = item['angle'] / 2   # how far past the corner the inside and outside of the bend reach before the mitre, less the gap
            bend['corners'].append({'at': grow['start'] if key == 'start' else width - grow['end'], 'side': -1.0 if key == 'start' else 1.0,
                                    'inside': radius / math.tan(half), 'outside': (radius + t) / math.tan(half),
                                    'shift': gap / 2 / max(abs(_dot(normal, d)), 1e-6), 'gap': gap,
                                    'plane': [_dot(normal, d), _dot(normal, o), _dot(normal, n)]})
        if relief != 'none':
            cuts += _relief_cuts(bend, [key for key in ('start', 'end') if insets[key] > TOLERANCE], 'rectangular' if relief == 'tear' else relief,
                                 relief_width, relief_depth)
        bends.append((bend, piece))
    insets = edge_insets
    for cut in cuts:   # reliefs first, so they never bite into the new flanges
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': cut}
    for bend, piece in bends:
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': piece}
        sheet['bends'].append(bend)
    result = _carry(native_solid(spec), solid)
    result['sheet'] = sheet
    return result


def flange_outline(points, t):
    """A flange's sketched outline: points (x along the edge from its start, y up the flange from where its flat part starts; z is not used) round
    a closed polygon. Its foot (the side lying on y = 0) is where the flange meets its bend; nothing may lie below it. Returns the polygon in
    metres with the foot's ends ('from', 'to') and its height, or None for no outline."""
    from mtstudio.kernel.geometry_kernel import _point
    if not points:
        return None
    polygon = [tuple(_point(p, 'outline')[:2]) for p in points]
    if len(polygon) > 2 and math.dist(polygon[0], polygon[-1]) < 1e-9:
        polygon.pop()
    if len(polygon) < 3:
        raise ValueError('A flange outline needs three points or more')
    tolerance = 1e-6 + 1e-3 * t
    if min(y for _, y in polygon) < -tolerance:
        raise ValueError('A flange outline lies on y = 0 and above: y is measured up the flange from where its flat part starts')
    foot = [x for x, y in polygon if abs(y) <= tolerance]
    if len(foot) < 2:
        raise ValueError('A flange outline needs a side on y = 0 (its foot, where the flange meets its bend)')
    low, high = min(foot), max(foot)
    run = sum(abs(b[0] - a[0]) for a, b in zip(polygon, polygon[1:] + polygon[:1]) if abs(a[1]) <= tolerance and abs(b[1]) <= tolerance)
    if high - low <= tolerance or abs(run - (high - low)) > tolerance:
        raise ValueError('A flange outline meets y = 0 along one straight side (its foot), not at separate points')
    if low < -tolerance:
        raise ValueError('A flange outline starts at x = 0 or later (x is measured along the edge from its start)')
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2
    if abs(area) <= tolerance ** 2:
        raise ValueError('A flange outline encloses no area')
    height = max(y for _, y in polygon)
    return {'polygon': [(x, 0.0 if abs(y) <= tolerance else y) for x, y in polygon], 'from': max(low, 0.0), 'to': high, 'height': height}


def outline_waste(bend, outline):
    """What the outline takes off a flange's flat part: the part's box (a hair wider and thicker) less the outline swept through the thickness, its foot
    pushed a little down into the bend so no face of the cut lies on the bend's end."""
    _, f, inner, _ = _bend_points(bend)
    a, t, d = bend['angle'], bend['thickness'], bend['d']
    n_c = _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))
    margin = 0.01 * t
    box = _box(_add(inner, _mul(-margin, d), _mul(margin, n_c)), _mul(bend['width'] + 2 * margin, d), _mul(bend['length'] + margin, f), _mul(-(t + 2 * margin), n_c))
    at = lambda x, y, depth: _add(inner, _mul(x - outline['from'], d), _mul(y if y > 0 else -margin, f), _mul(depth, n_c))
    loops = [[at(x, y, depth) for x, y in outline['polygon']] for depth in (2 * margin, -(t + 2 * margin))]
    return {'op': 'boolean', 'kind': 'difference', 'a': box, 'b': {'op': 'loft_outlines', 'loops': loops}}


def edge_flange(raw):
    return flanges(raw)


HEM_STYLES = ('open', 'closed', 'teardrop', 'rolled', 'double')      # double: audit SM-019 round 3, Inventor's double hem


def hem(raw):
    """A hem in one of three styles. open: folded flat back with `gap` between the layers. closed: the layers touch (a gap of a fiftieth of the thickness, a flat
    crush). teardrop: folded on past 180 degrees (200) around a round opening whose diameter is `gap` but at least 1.5 times the thickness."""
    from mtstudio.kernel.geometry_kernel import _num
    style = _choice(raw, 'style', HEM_STYLES, 'open')
    sheet = sheet_of(raw['sheet'])
    gap = _num(raw['gap'] if raw.get('gap') is not None else sheet.get('ruleOptions', {}).get('hemGap', 0.5) / 1000, 'gap', positive=True)
    t = sheet_of(raw['sheet'])['thickness']
    radius = _num(raw.get('radius') or 0.0, 'radius', nonnegative=True)      # teardrop and rolled: the inside radius of the curl (0: from the gap)
    raw = {key: value for key, value in raw.items() if key != 'lengthFrom'}      # position and flip are the hem's own (audit SM-019)
    if raw.get('cornerGap') is not None:      # SolidWorks' miter gap: hems that meet at a corner are mitred, that gap apart
        raw['corner'] = 'closed'
    if style == 'closed':
        return flanges(raw, angle=math.pi, radius=t * 0.01, what='Hem')
    if style == 'teardrop':
        return flanges(raw, angle=math.radians(200), radius=radius or max(gap, 1.5 * t) / 2, what='Hem', max_angle=math.radians(200))
    if style == 'rolled':      # a curl: the edge rolled round 270 degrees on the radius, its short flat end pointing back at the sheet
        angle = _num(raw.get('rollAngle') or math.radians(270), 'rollAngle')
        if not math.pi / 2 <= angle <= math.radians(330):
            raise ValueError('A rolled hem turns 90 to 330 degrees')
        return flanges(raw, angle=angle, radius=radius or max(gap, t), what='Hem', max_angle=math.radians(330))
    if style == 'double':
        return _double_hem(raw, gap)
    return flanges(raw, angle=math.pi, radius=gap / 2, what='Hem')


def _double_hem(raw, gap):
    """A double hem (design tools audit SM-019, round 3, 2026-12-09; Inventor's Double hem): each edge folded back flat over the face picked, as an
    open hem with `gap`, and the end of that return folded back again over its outer face, the same length and gap: three layers in a Z. Built as two
    chained hems, so the flat pattern, DXF and bend table list both bends."""
    solid = raw['sheet']
    shared = {key: raw[key] for key in ('bendTable', 'kFactor') if raw.get(key) is not None}
    for point in raw.get('at') or []:
        before = len(sheet_of(solid)['bends'])
        solid = flanges({**raw, 'sheet': solid, 'at': [point]}, angle=math.pi, radius=gap / 2, what='Hem')
        first = sheet_of(solid)['bends'][before]
        _, f, _, outer = _bend_points(first)
        free = _add(outer, _mul(first['length'], f), _mul(first['width'] / 2, first['d']))   # the middle of the return's end, on its outer face
        solid = flanges({**shared, 'sheet': solid, 'at': [{'coordinates': free}], 'length': raw['length']}, angle=math.pi, radius=gap / 2, what='Hem')
    if not raw.get('at'):
        raise ValueError('A hem needs a point on each edge to fold (at)')
    return solid


# ---------------------------------------------------------------- flat pattern
def _frame_map(source_origin, source_axes, target_origin, target_axes):
    def point(x):
        rel = _sub(x, source_origin)
        return _add(target_origin, *[_mul(_dot(rel, s), t) for s, t in zip(source_axes, target_axes)])

    def vector(v):
        return _add(*[_mul(_dot(v, s), t) for s, t in zip(source_axes, target_axes)])
    return point, vector


IDENTITY = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]


def _matrix_map(matrix):
    def point(x):
        return [sum(matrix[r][c] * x[c] for c in range(3)) + matrix[r][3] for r in range(3)]

    def vector(v):
        return [sum(matrix[r][c] * v[c] for c in range(3)) for r in range(3)]
    return point, vector


def flat_layout(sheet, kept=()):
    """Where each bend lies in the flat pattern. For each bend: the flat strip of its bend zone (corner, width vector,
    length vector, thickness vector), the box its flange occupies on the folded part (same four), and the 3 x 4
    rigid matrix that lays that flange flat beside the bend zone.
    kept: indices of bends that stay bent (a partial unfold): such a bend and its flange move with the panel they hang on, unbent
    (its item has kept True, no zone, and that panel's matrix); its children unfold from where it puts them."""
    identity = (lambda x: list(x), lambda v: list(v))
    maps, layout, matrices = [], [], []
    for index, bend in enumerate(sheet['bends']):
        if index in kept:
            matrix = IDENTITY if bend['parent'] < 0 else matrices[bend['parent']]
            maps.append(identity if bend['parent'] < 0 else maps[bend['parent']])
            matrices.append(matrix)
            layout.append({'bend': bend, 'index': len(layout), 'kept': True, 'matrix': matrix})
            continue
        to_point, to_vector = identity if bend['parent'] < 0 else maps[bend['parent']]
        E, o, d, n = to_point(bend['start']), to_vector(bend['o']), to_vector(bend['d']), to_vector(bend['n'])
        allowance = bend_allowance(bend)
        a, t, width = bend['angle'], bend['thickness'], bend['width']
        _, f, inner, _ = _bend_points(bend)
        n_c = _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))
        target = _add(E, _mul(allowance, o))
        maps.append(_frame_map(inner, (f, bend['d'], n_c), target, (o, d, n)))
        rotation = [[sum(tv[r] * sv[c] for sv, tv in zip((f, bend['d'], n_c), (o, d, n))) for c in range(3)] for r in range(3)]
        shift = _sub(target, [_dot(row, inner) for row in rotation])
        cuts = []   # a closed corner: the bend zone is cut on the chord from the corner to where the bend's outside meets the mitre
        for item in bend.get('corners', []):   # a plane through the corner and the mitre's ends on both faces, so the bend meets its flange's bevel
            corner, side = _add(E, _mul(item['at'], d)), item['side']
            a = _add(corner, _mul(-item['shift'] * side, d))
            b = _add(corner, _mul(allowance, o), _mul((item['inside'] - item['shift']) * side, d))
            c = _add(corner, _mul(-t, n), _mul(allowance, o), _mul((item['outside'] - item['shift']) * side, d))
            u, v = _sub(b, a), _sub(c, a)
            across = _unit([u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], 'Corner cut')
            if _dot(across, d) * side > 0:
                across = _mul(-1, across)
            cuts.append((a, across))
        layout.append({'bend': bend, 'index': len(layout), 'zone': (E, _mul(width, d), _mul(allowance, o), _mul(-t, n)), 'zone_cuts': cuts,
                       'panel': (inner, _mul(width, bend['d']), _mul(bend['length'], f), _mul(-t, n_c)),
                       'matrix': [rotation[r] + [shift[r]] for r in range(3)], 'flat': {'start': E, 'd': d, 'o': o, 'n': n}})
        matrices.append(layout[-1]['matrix'])
    return layout


def make_strip(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    corner, width, length = s['corner'], s['width'], s['length']
    polygon = BRepBuilderAPI_MakePolygon()
    for p in (corner, _add(corner, width), _add(corner, width, length), _add(corner, length)):
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*s['thickness'])).Shape()


def _box(corner, width, length, thickness):
    return {'op': 'sheet_strip', 'corner': corner, 'width': width, 'length': length, 'thickness': thickness}


def corner_planes(bend, corner):
    """A closed corner's trim planes in the model, as ((origin, normal) of the mitre, (origin, normal) of the flat part's cut or None). The mitre
    trims the bend (and, with no cut, the flange too); a cut (Closed corner overlap or underlap, ops/sheet_closed_corner.py) ends the flat part on
    the other flange's face. Both are kept in the bend's own frame (d, o, n), so they move with the sheet."""
    axes = (bend['d'], bend['o'], bend['n'])
    normal = _add(*[_mul(c, axis) for c, axis in zip(corner['plane'], axes)])
    mitre = (_add(bend['start'], _mul(corner['at'], bend['d']), _mul(corner['gap'] / 2, normal)), normal)
    cut = corner.get('cut')
    if not cut:
        return mitre, None
    return mitre, (_add(bend['start'], *[_mul(c, axis) for c, axis in zip(cut['origin'], axes)]), _add(*[_mul(c, axis) for c, axis in zip(cut['normal'], axes)]))


def corner_trimmed(piece, bend, corner):
    """A bend-and-flange piece trimmed at one closed corner: on the mitre, or, where the corner has a cut, the bend on the mitre and the flat part on
    the cut (the plane through the end of the bend, square to the flange, parts the two)."""
    (origin, normal), cut = corner_planes(bend, corner)
    mitred = {'op': 'trim', 'solid': piece, 'origin': origin, 'normal': normal, 'keep': 'above'}
    if cut is None:
        return mitred
    _, f, inner, _ = _bend_points(bend)
    within = {'op': 'trim', 'solid': mitred, 'origin': inner, 'normal': f, 'keep': 'below'}
    flat = {'op': 'trim', 'solid': {'op': 'trim', 'solid': piece, 'origin': cut[0], 'normal': cut[1], 'keep': 'above'}, 'origin': inner, 'normal': f, 'keep': 'above'}
    return {'op': 'boolean', 'kind': 'union', 'a': within, 'b': flat}


def _kept_piece(bend, folded):
    """A bend that stays bent in a partial unfold: the folded part within the bend and its flange (closed corners trimmed as the flange is)."""
    piece = {'op': 'sheet_bend', **{key: bend[key] for key in ('start', 'd', 'o', 'n', 'width', 'thickness', 'radius', 'angle', 'length')}}
    for corner in bend.get('corners', []):
        piece = corner_trimmed(piece, bend, corner)
    return {'op': 'boolean', 'kind': 'intersection', 'a': folded, 'b': piece}


def _unfold_swept(solid, sheet):
    """The flat pattern of a sheet whose flanges are swept ones (geometry_sheet_swept): the sheet as it was before the first swept flange, and for each
    flange the strip it lies in when flat. Not made for cuts made after a swept flange. (With straight bends too, `unfold` does it.)"""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid
    from mtstudio.kernel.geometry_sheet_swept import strip_spec
    if sheet.get('flat'):
        return solid
    spec = sheet['swept'][0]['before']
    for flange in sheet['swept']:
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': strip_spec(flange['flat'])}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = {**sheet, 'flat': True}
    return result


def unfold(raw, kept=()):
    """The flat pattern (see _unfold), with any corner trims (geometry_sheet_extras.corner_trim) cut out of it."""
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_sheet_joined import check_flat, check_one_sheet
    sheet = sheet_of(raw['sheet'])
    check_one_sheet(sheet)
    result = _unfold(raw, kept)
    if not (kept or sheet.get('curved') or sheet.get('swept') or sheet.get('flat')):
        check_flat(sheet, shape_of(result))
    if sheet.get('flat_trims') and not sheet.get('flat') and not kept:
        from mtstudio.kernel.geometry_sheet_extras import apply_flat_trims
        result = {**apply_flat_trims(result, sheet), 'sheet': result['sheet']}
    return result


FLAT_KEEPS = ('id', 'label', 'producer_method_instance_id', 'output_port', 'provenance')


def flattened(mesh):
    """Sheet > Flatten (audit SM-005, 2026-12-08): a shown sheet-metal body as its flat pattern, for the view only (no FlatPattern module is added
    and the model's outputs stay folded). It keeps the body's id, label and where it came from, so the Browser, picks and colours still find it.
    A sheet with no bends, one already flat, or one the flat pattern cannot lay out is shown as it is."""
    sheet = mesh.get('sheet') if isinstance(mesh, dict) else None
    if not sheet or sheet.get('flat') or not (sheet.get('bends') or sheet.get('swept')):
        return mesh
    try:
        flat = unfold({'sheet': mesh})
    except (ValueError, RuntimeError, KeyError):
        return mesh
    return {**flat, **{key: mesh[key] for key in FLAT_KEEPS if key in mesh}, 'flattened': True}


def _unfold(raw, kept=()):
    """The flat pattern: the base as it is and each flange as it is (holes and cuts included) laid flat beside its
    edge, the bend zone between them taking its allowance a (r + k t).
    kept: indices of bends left bent (Unfold with some bends picked): they and their flanges move with their panel as they are."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('curved'):
        if sheet.get('flat_spec'):      # a rolled wall or a cone: the blank it was rolled from
            if sheet.get('flat'):
                return solid
            result = _carry(native_solid(sheet['flat_spec']), solid)
            result['sheet'] = {**sheet, 'flat': True}
            return result
        if sheet.get('loft_rings'):      # a hopper or a lofted bend with flat sides: the sides laid out as a net
            from mtstudio.kernel.geometry_sheet_more import flat_loft
            if sheet.get('flat'):
                return solid
            result = _carry(native_solid(flat_loft(sheet['loft_rings'], sheet['origin'])), solid)
            result['sheet'] = {**sheet, 'flat': True}
            return result
        raise ValueError('A flat pattern of this curved sheet is not made: it is not a cylinder, a cone, or a loft with flat sides')
    if sheet.get('swept') and not sheet['bends']:
        return _unfold_swept(solid, sheet)
    swept = sheet.get('swept') or []      # swept flanges together with straight bends: the straight ones unfold as ever from the sheet as it was before the first swept flange
    kept = frozenset(kept)
    if sheet.get('flat'):
        if sheet.get('kept'):
            raise ValueError('This sheet is only partly unfolded (some bends were left bent): Refold it, then make the flat pattern')
        return solid
    t, origin, normal = sheet['thickness'], sheet['origin'], sheet['normal']
    folded = spec_of(solid)
    if sheet.get('restore'):      # gussets pressed across bends are not part of the blank: the sheet put back inside each one's box
        from mtstudio.kernel.geometry_sheet_gusset import restored
        folded = restored(folded, sheet)
    spec = swept[0]['before'] if swept else folded
    if sheet['bends'] or sheet.get('forms') or sheet.get('beads'):   # keep only the base slab of the folded part (forms pressed out of it are trimmed off); each flange comes back flat
        spec = {'op': 'trim', 'solid': spec, 'origin': _add(origin, _mul(t, normal)), 'normal': normal, 'keep': 'below'}
        spec = {'op': 'trim', 'solid': spec, 'origin': origin, 'normal': normal, 'keep': 'above'}
        if sheet.get('base_clip'):   # a shelled solid converted to sheet metal: its base is the inside face of the floor, through the thickness (ops/sheet_convert.py)
            spec = sheet['base_clip']
        for bend in sheet['bends']:   # the start of a bend still lies within the base's thickness: clear it, its flat strip replaces it
            if bend['parent'] < 0:
                margin = 0.01 * t
                clear = _box(_add(bend['start'], _mul(margin, bend['n'])), _mul(bend['width'], bend['d']),
                             _mul(bend['radius'] + 1.01 * t, bend['o']), _mul(-(t + 2 * margin), bend['n']))
                spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': clear}
    for form in sheet.get('forms') or []:   # a form (dimple, bead, louver) is not part of the blank: the sheet is put back where it was pressed out
        for fill in form['fill']:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': fill}
    tabs = {}      # what stands out of a flange in its plane (a tab, a piece joined on): laid out with it, with the cuts made in it since
    for tab in sheet.get('tabs') or []:
        tabs.setdefault(tab['panel'], []).append({'op': 'boolean', 'kind': 'intersection', 'a': folded, 'b': tab['piece']})

    def with_its_tabs(spec, item):
        for piece in tabs.get(item['index'], []):
            if item['matrix'] != IDENTITY:
                piece = {'op': 'transform', 'kind': 'frame', 'matrix': item['matrix'], 'base': piece}
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': piece}
        return spec

    for item in flat_layout(sheet, kept):
        if item.get('kept'):
            part = _kept_piece(item['bend'], folded)
            if item['matrix'] != IDENTITY:
                part = {'op': 'transform', 'kind': 'frame', 'matrix': item['matrix'], 'base': part}
            spec = with_its_tabs({'op': 'boolean', 'kind': 'union', 'a': spec, 'b': part}, item)
            continue
        zone = _box(*item['zone'])
        for origin, normal in item['zone_cuts']:
            zone = {'op': 'trim', 'solid': zone, 'origin': origin, 'normal': normal, 'keep': 'above'}
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': zone}
        for cut in sheet.get('cuts') or []:   # a round hole made after this bend existed and crossing it: its outline unrolled into the zone
            if item['index'] >= cut['after']:
                continue
            outline = bend_shape_outline(item['bend'], cut['tool'], item['flat']) if 'tool' in cut else bend_hole_outline(item['bend'], cut, item['flat'])
            if outline:
                spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': bend_hole_tool(outline, item['flat'], t)}
        box = _box(*item['panel'])
        bend = item['bend']
        for corner in bend.get('corners', []):   # at a closed corner the flange stops at the mitre (or its cut); so does the box that cuts it out
            mitre, cut = corner_planes(bend, corner)
            origin, normal = cut or mitre
            box = {'op': 'trim', 'solid': box, 'origin': origin, 'normal': normal, 'keep': 'above'}
        panel = {'op': 'boolean', 'kind': 'intersection', 'a': folded, 'b': box}
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': {'op': 'transform', 'kind': 'frame', 'matrix': item['matrix'], 'base': panel}}
        spec = with_its_tabs(spec, item)
    from mtstudio.kernel.geometry_sheet_swept import strip_spec
    for flange in swept:      # each swept flange as the strip it lies in when flat (geometry_sheet_swept)
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': strip_spec(flange['flat'])}
    if sheet.get('flat_cuts') and kept:   # cut on the flat before it was refolded, laid out for a full flat: only cuts across the zones now flat matter
        from mtstudio.kernel.geometry_sheet_options import zone_cuts_moved
        spec = {'op': 'p6_flat_less', 'flat': spec, 'cuts': zone_cuts_moved(sheet, sheet['flat_cuts'], frozenset(), kept)}
    elif sheet.get('flat_cuts'):   # cut on the flat before it was refolded (Sheet > Flat > Unfold, cut, Refold: mtstudio/kernel/ops/sheet_convert.py)
        spec = {'op': 'p6_flat_less', 'flat': spec, 'cuts': sheet['flat_cuts']}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = {**sheet, 'flat': True}
    return result


# ---------------------------------------------------------------- round holes through a bend
HOLE_SAMPLES = 48


def bend_hole_outline(bend, cut, flat):
    """Where a round hole (a cylinder cut out of the sheet) lies in a bend's flat zone: the cylinder's intersection with the bend's neutral surface,
    unrolled (an arc of the neutral cylinder of radius r + k t becomes a length of that radius times the angle). Points whose angle falls outside the bend
    are held on its edge, so a hole that runs on into a flat part only cuts the zone's share. Returns the outline as flat points on the zone's top face,
    or None when the hole does not meet the bend (or runs along its axis)."""
    E, d, o, n = bend['start'], bend['d'], bend['o'], bend['n']
    r, k, a, width = bend['radius'], bend['k'], bend['angle'], bend['width']
    rho = r + k * bend['thickness']
    centre = _add(E, _mul(r, n))
    axis = _unit(_sub(cut['end'], cut['start']))

    def perp(v):
        return _sub(v, _mul(_dot(v, d), d))
    wa = perp(axis)
    quad_a = _dot(wa, wa)
    if quad_a < 1e-9:
        return None   # the hole runs along the bend's axis: it does not cross the bend
    helper = [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0]
    e1 = _unit(_sub(helper, _mul(_dot(helper, axis), axis)))
    e2 = [axis[1] * e1[2] - axis[2] * e1[1], axis[2] * e1[0] - axis[0] * e1[2], axis[0] * e1[1] - axis[1] * e1[0]]
    outline, inside = [], 0
    for index in range(HOLE_SAMPLES):
        psi = 2 * math.pi * index / HOLE_SAMPLES
        start = _add(cut['start'], _mul(cut['radius'] * math.cos(psi), e1), _mul(cut['radius'] * math.sin(psi), e2))
        w0 = perp(_sub(start, centre))
        b_half, c_term = _dot(w0, wa), _dot(w0, w0) - rho * rho
        disc = b_half * b_half - quad_a * c_term
        if disc < 0:
            continue
        reached = None
        for root in ((-b_half - math.sqrt(disc)) / quad_a, (-b_half + math.sqrt(disc)) / quad_a):
            point = _add(start, _mul(root, axis))
            q = _sub(point, centre)
            phi = math.atan2(_dot(q, o), -_dot(q, n))
            if -0.5 * a <= phi <= 1.5 * a:   # near the bend: the other root is on the far side of the neutral cylinder
                reached = (phi, _dot(_sub(point, E), d))
                break
        if reached is None:
            continue
        phi, along = reached
        inside += 0 <= phi <= a and 0 <= along <= width
        phi, along = min(max(phi, 0.0), a), min(max(along, 0.0), width)
        outline.append(_add(flat['start'], _mul(phi * rho, flat['o']), _mul(along, flat['d'])))
    return outline if inside >= 3 and len(outline) >= HOLE_SAMPLES // 2 else None


def bend_shape_outline(bend, tool, flat):
    """Where a cut of any shape (a slot, a pocket, a notch) lies in a bend's flat zone: the tool's part that is inside the bend's
    material (the annulus between the inside and the outside radius, over the bend's angle and width), its edges sampled and
    unrolled like a hole's (an arc of the neutral cylinder becomes a length of its radius times the angle), and the convex hull
    of those points as the outline on the zone's top face. A concave cut across a bend is drawn as its hull. None when the tool
    does not touch the bend."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import occ_edge
    E, d, o, n = bend['start'], bend['d'], bend['o'], bend['n']
    r, t, k, a, width = bend['radius'], bend['thickness'], bend['k'], bend['angle'], bend['width']
    rho = r + k * t
    centre = _add(E, _mul(r, n))
    margin = 0.02 * t
    origin = _add(centre, _mul(width + margin, d))
    axes = gp_Ax2(gp_Pnt(*origin), gp_Dir(*_mul(-1, d)), gp_Dir(*_mul(-1, n)))   # angle 0 on the flat leg, turning towards the flange
    sector = BRepPrimAPI_MakeCylinder(axes, r + t + margin, width + 2 * margin, a).Shape()
    inner = BRepPrimAPI_MakeCylinder(axes, r - margin, width + 2 * margin, 2 * math.pi).Shape()
    zone = tuned_boolean(BRepAlgoAPI_Cut, sector, inner).Shape()
    try:
        inside = tuned_boolean(BRepAlgoAPI_Common, build_shape(tool), zone).Shape()
    except Exception:
        return None
    box = Bnd_Box()
    BRepBndLib.Add_s(inside, box)
    if box.IsVoid():
        return None
    points, explorer = [], TopExp_Explorer(inside, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        explorer.Next()
        sampler = GCPnts_QuasiUniformDeflection(curve, 2e-5)
        if not sampler.IsDone():
            continue
        for i in range(1, sampler.NbPoints() + 1):
            q = curve.Value(sampler.Parameter(i))
            v = _sub((q.X(), q.Y(), q.Z()), centre)
            phi = math.atan2(_dot(v, o), -_dot(v, n))
            along = _dot(_sub((q.X(), q.Y(), q.Z()), E), d)
            phi, along = min(max(phi, 0.0), a), min(max(along, 0.0), width)
            points.append((phi * rho, along))
    hull = _convex_hull(points)
    if len(hull) < 3:
        return None
    return [_add(flat['start'], _mul(s, flat['o']), _mul(w, flat['d'])) for s, w in hull]


def _convex_hull(points):
    """Andrew's monotone chain: the hull of 2D points, counter-clockwise, without repeats."""
    unique = sorted({(round(p[0], 9), round(p[1], 9)) for p in points})
    if len(unique) < 3:
        return unique

    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    lower, upper = [], []
    for p in unique:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(unique):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def bend_hole_tool(outline, flat, thickness):
    """A prism through the flat zone's thickness on an unrolled hole outline."""
    margin = 0.01 * thickness
    top = [_add(p, _mul(margin, flat['n'])) for p in outline]
    loop = [{'kind': 'line', 'a': list(top[i]), 'b': list(top[(i + 1) % len(top)])} for i in range(len(top))]
    return {'op': 'sketch_extrude', 'loops': [loop], 'normal': list(flat['n']), 'vector': list(_mul(-(thickness + 2 * margin), flat['n']))}


# ---------------------------------------------------------------- design-rule check
# The design rules' thresholds, in thicknesses: a sheet rule can set its own (audit SM-015, 2026-12-08: they were fixed).
CHECK_DEFAULTS = {'minFlangeRatio': 4.0, 'holeBendRatio': 2.5, 'minHoleRatio': 1.0}


def _check_threshold(sheet, key):
    try:
        value = float((sheet.get('ruleOptions') or {}).get(key, CHECK_DEFAULTS[key]))
    except (TypeError, ValueError):
        return CHECK_DEFAULTS[key]
    return value if value > 0 else CHECK_DEFAULTS[key]


def _gaps_on_base(cut, bends):
    """[(bend number, distance from the hole's centre to the bend line)] of the bends on the base that the hole lies beside."""
    out = []
    for index, bend in enumerate(bends[:cut['after']]):
        if bend['parent'] >= 0:
            continue
        along = _dot(_sub(cut['start'], bend['start']), bend['d'])
        if -cut['radius'] <= along <= bend['width'] + cut['radius']:
            out.append((index, _dot(_sub(bend['start'], cut['start']), bend['o'])))      # along the base, from the hole to the bend line
    return out


def sheet_findings(meshes):
    """The manufacturability checks of every sheet-metal part, as [(label, [(check, problems, ok text)])]; each problem is
    {'text', 'bend' or 'hole': its number, 'points': where it is on the folded part (a bend line's two ends, or a hole's centre)}.
    Rules of thumb for press-brake and punch work, each a number of thicknesses the part's rule may change: a bend radius of at least the
    thickness (minBendRatio); a flange of at least 4 (minFlangeRatio); a hole edge at least 2.5 (holeBendRatio) plus the bend radius from a bend;
    a hole at least 1 (minHoleRatio) across."""
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    found = []
    for label, mesh in parts:
        sheet = mesh['sheet']
        t, bends = sheet['thickness'], sheet['bends']
        mm = lambda value: f'{value * 1000:g} mm'
        line = lambda b: [list(b['start']), _add(b['start'], _mul(b['width'], b['d']))] if 'start' in b and 'd' in b else []
        rows = []
        ratio = min_bend_ratio(sheet.get('rule'))
        least = ratio * t
        under = f'the thickness {mm(t)}' if ratio == 1 else f"the rule's {ratio:g} x thickness ({mm(least)})"
        rows.append(('bend radius', [{'text': f"bend {i + 1}: radius {mm(b['radius'])} is under {under} (risk of cracking)", 'bend': i + 1, 'points': line(b)}
                                     for i, b in enumerate(bends) if b['radius'] < least - 1e-9],
                     (f'{len(bends)} bends, radius at least the thickness ({mm(t)})' if ratio == 1 else f"{len(bends)} bends, radius at least the rule's {ratio:g} x thickness ({mm(least)})") if bends else 'no bends'))
        radii = (sheet.get('ruleOptions') or {}).get('radii') or []
        if radii:      # a gauge rule lists the radii its tools bend (audit SM-007): a bend of another radius needs other tooling
            allowed = ', '.join(f'{float(value):g}' for value in radii)
            rows.append(('rule radii', [{'text': f"bend {i + 1}: radius {mm(b['radius'])} is not one the rule's tools bend ({allowed} mm)", 'bend': i + 1, 'points': line(b)}
                                        for i, b in enumerate(bends) if not any(abs(b['radius'] * 1000 - float(value)) <= 0.01 for value in radii)],
                         f'every bend is one of the rule radii ({allowed} mm)' if bends else 'no bends'))
        flange = _check_threshold(sheet, 'minFlangeRatio')
        rows.append(('flange length', [{'text': f"bend {i + 1}: flange {mm(b['length'])} is under the {flange:g} x thickness minimum ({mm(flange * t)})", 'bend': i + 1, 'points': line(b)}
                                       for i, b in enumerate(bends) if b['length'] < flange * t - 1e-9], f'every flange is at least {flange:g} x thickness'))
        near, small = [], []
        clear, smallest = _check_threshold(sheet, 'holeBendRatio'), _check_threshold(sheet, 'minHoleRatio')
        for number, cut in enumerate(sheet.get('cuts') or [], 1):
            if 'tool' in cut:   # a slot or pocket is not a round hole: the hole rules do not apply to it
                continue
            centre = cut['start']
            if 2 * cut['radius'] < smallest * t - 1e-9:
                under_text = f'the thickness {mm(t)}' if smallest == 1 else f'{smallest:g} x thickness ({mm(smallest * t)})'
                small.append({'text': f"hole {number}: {mm(2 * cut['radius'])} across is under {under_text}", 'hole': number, 'points': [list(centre)]})
            for index, gap in cut['gaps'] if 'gaps' in cut else _gaps_on_base(cut, bends):      # gaps: measured on the flat the hole is in (bent_sheet.py)
                limit = clear * t + bends[index]['radius']
                if 0 < gap - cut['radius'] < limit - 1e-9:
                    near.append({'text': f"hole {number}: its edge is {mm(gap - cut['radius'])} from bend {index + 1}, under {mm(limit)}", 'hole': number, 'points': [list(centre)]})
        rows.append(('hole to bend', near, f'no hole closer to a bend than {clear:g} x thickness + radius'))
        rows.append(('hole size', small, 'no hole narrower than the thickness' if smallest == 1 else f'no hole narrower than {smallest:g} x thickness'))
        found.append((label, rows))
    return found


def sheet_check(meshes):
    """CSV of manufacturability checks for every sheet-metal part (sheet_findings): bend radius against thickness, flange length, holes close to a bend
    and holes smaller than the thickness."""
    import csv
    import io
    found = sheet_findings(meshes)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'check', 'status', 'detail'])
    warnings = 0
    for label, rows in found:
        for check, problems, ok_text in rows:
            warnings += bool(problems)
            writer.writerow([label, check, 'warn' if problems else 'ok', '; '.join(item['text'] for item in problems) if problems else ok_text])
    writer.writerow(['TOTAL', 'checks', f'{warnings} warnings' if warnings else 'all ok', f'{len(found)} sheet-metal parts checked'])
    return out.getvalue().encode('utf-8')


def sheet_check_overlay(meshes):
    """What Analysis > Check > Sheet check draws on the folded part (audit SM-015, 2026-12-08: the results were only a CSV): each failing bend as a red line along
    its bend line, each failing hole as a marker at its centre, and the rows of the CSV as the table."""
    found = sheet_findings(meshes)
    lines, markers, rows = [], [], []
    for label, checks in found:
        name = '' if len(found) == 1 else f'{label}: '      # one part: its name on every hole hid the part
        for check, problems, ok_text in checks:
            rows.append({'part': label, 'check': check, 'status': 'warn' if problems else 'ok', 'detail': '; '.join(item['text'] for item in problems) or ok_text})
            for item in problems:
                if not item['points']:
                    continue
                if 'bend' in item:
                    lines.append({'points': item['points'], 'color': '#d9453b', 'width': 4})
                    markers.append({'at': _mul(0.5, _add(*item['points'])), 'label': f"{name}bend {item['bend']}", 'color': '#d9453b'})
                else:
                    markers.append({'at': item['points'][0], 'label': f"{name}hole {item['hole']}", 'color': '#e8b030'})
    return {'rows': rows, 'warnings': sum(row['status'] == 'warn' for row in rows), 'parts': len(found), 'lines': lines, 'markers': markers}


# ---------------------------------------------------------------- shop output: bend table and DXF
def _parts(meshes):
    """The sheet-metal parts of a model, as (label, mesh). Flat patterns stand for their parts when the model has any."""
    sheets = [mesh for mesh in meshes if isinstance(mesh.get('sheet'), dict)]
    flat = [mesh for mesh in sheets if mesh['sheet'].get('flat')]
    chosen = flat or sheets
    return [(str(mesh.get('label') or mesh.get('output_port') or f'part {i + 1}'), mesh) for i, mesh in enumerate(chosen)]


def _direction(item, normal):
    return 'up' if _dot(item['flat']['n'], normal) > 0 else 'down'


def _no_parts():
    return ValueError('The model has no sheet-metal parts: start one with Sheet Metal > Base flange')


def bend_table(meshes):
    """CSV: one row per bend of every sheet-metal part, as a press-brake operator reads it. press_order is a suggested bending sequence:
    the bends furthest out along the chain of flanges first (they need the part still flat behind them), hems before plain bends at the
    same depth, else in the order they were made."""
    import csv
    import io
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['part', 'bend', 'direction', 'angle_deg', 'inside_radius_mm', 'thickness_mm', 'k_factor',
                     'bend_allowance_mm', 'bend_deduction_mm', 'flange_length_mm', 'bend_length_mm', 'on', 'press_order'])
    for label, mesh in parts:
        sheet = mesh['sheet']
        order = press_order(sheet['bends'])
        for number, item in enumerate(flat_layout(sheet), 1):
            bend = item['bend']
            a, r, t = bend['angle'], bend['radius'], bend['thickness']
            allowance = bend_allowance(bend)
            deduction = 2 * (r + t) * math.tan(a / 2) - allowance if a < math.radians(179) else None
            writer.writerow([label, number, _direction(item, sheet['normal']), f'{math.degrees(a):.6g}', f'{r * 1000:.6g}', f'{t * 1000:.6g}',
                             f"{bend['k']:.6g}", f'{allowance * 1000:.6g}', '' if deduction is None else f'{deduction * 1000:.6g}',
                             f"{bend['length'] * 1000:.6g}", f"{bend['width'] * 1000:.6g}", 'base' if bend['parent'] < 0 else f"bend {bend['parent'] + 1}",
                             order[number - 1]])
    return out.getvalue().encode('utf-8')


def press_order(bends):
    """The suggested place of each bend in the bending sequence (1 first): deepest along its chain of flanges first, hems first at a depth."""
    def depth(index):
        steps = 0
        while bends[index]['parent'] >= 0 and steps <= len(bends):
            index, steps = bends[index]['parent'], steps + 1
        return steps
    ranked = sorted(range(len(bends)), key=lambda i: (-depth(i), -(bends[i]['angle'] > math.radians(170)), i))
    place = {index: rank for rank, index in enumerate(ranked, 1)}
    return [place[i] for i in range(len(bends))]


def _flat_shape(mesh):
    from mtstudio.kernel.geometry_kernel import shape_of
    return shape_of(mesh if mesh['sheet'].get('flat') else unfold({'sheet': mesh}))


def _outline_edges(shape, sheet):
    """The edges of the flat pattern's faces that look along the base normal (the cut outline and its holes)."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.occ_compat import occ_edge
    edges = []
    for face in _unique_faces(shape):
        face_normal = _face_normal(face)
        if face_normal is None or _dot(face_normal, sheet['normal']) < 1 - 1e-6:
            continue
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            edges.append(occ_edge(explorer.Current()))
            explorer.Next()
    if not edges:
        raise ValueError('The flat pattern has no face parallel to its base: it could not be outlined')
    return edges


class _Dxf:
    """A small ASCII DXF (R12 entities, millimetres) of lines, arcs, circles and text on named layers."""
    LAYERS = {'CUT': 7, 'BEND_UP': 3, 'BEND_DOWN': 1, 'LABEL': 8}

    def __init__(self):
        self.rows = []

    def _put(self, *pairs):
        for code, value in pairs:
            self.rows += [str(code), f'{value:.6f}' if isinstance(value, float) else str(value)]

    def line(self, layer, a, b):
        self._put((0, 'LINE'), (8, layer), (10, float(a[0])), (20, float(a[1])), (30, 0.0), (11, float(b[0])), (21, float(b[1])), (31, 0.0))

    def circle(self, layer, centre, radius):
        self._put((0, 'CIRCLE'), (8, layer), (10, float(centre[0])), (20, float(centre[1])), (30, 0.0), (40, float(radius)))

    def arc(self, layer, centre, radius, start_deg, end_deg):
        self._put((0, 'ARC'), (8, layer), (10, float(centre[0])), (20, float(centre[1])), (30, 0.0), (40, float(radius)),
                  (50, float(start_deg)), (51, float(end_deg)))

    def text(self, layer, at, height, words):
        self._put((0, 'TEXT'), (8, layer), (10, float(at[0])), (20, float(at[1])), (30, 0.0), (40, float(height)), (1, words))

    def bytes(self):
        head = ['0', 'SECTION', '2', 'HEADER', '9', '$INSUNITS', '70', '4', '0', 'ENDSEC',
                '0', 'SECTION', '2', 'TABLES', '0', 'TABLE', '2', 'LAYER', '70', str(len(self.LAYERS))]
        for name, colour in self.LAYERS.items():
            head += ['0', 'LAYER', '2', name, '70', '0', '62', str(colour), '6', 'CONTINUOUS']
        head += ['0', 'ENDTAB', '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES']
        return '\n'.join(head + self.rows + ['0', 'ENDSEC', '0', 'EOF', '']).encode('ascii', 'replace')


def _flat_drawing(mesh, keep_samples=False):
    """One part's flat pattern in its base plane, in millimetres: [('line', a, b) | ('circle', c, r) | ('arc', c, r, from, to)
    | ('bend', a, b, 'up'/'down', angle_deg, inside_radius_mm)]. keep_samples: a free curve (spline, ellipse) comes as ('samples', points) instead
    of short lines, for the DXF option that writes it as arcs (geometry_sheet_options)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from mtstudio.kernel.sketch import plane_basis
    sheet = mesh['sheet']
    u, v, _ = plane_basis(sheet['normal'], sheet.get('along'))      # along: the fibres of a flat ply (geometry_ply_drape)
    origin = sheet['origin']

    def flat(p):
        rel = _sub(p, origin)
        return (_dot(rel, u) * 1000, _dot(rel, v) * 1000)

    def at(curve, parameter):
        q = curve.Value(parameter)
        return flat((q.X(), q.Y(), q.Z()))
    drawn = []
    for edge in _outline_edges(_flat_shape(mesh), sheet):
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        a, b = at(curve, first), at(curve, last)
        if curve.GetType() == GeomAbs_Line:
            drawn.append(('line', a, b))
        elif curve.GetType() == GeomAbs_Circle:
            c = curve.Circle().Location()
            centre, radius = flat((c.X(), c.Y(), c.Z())), curve.Circle().Radius() * 1000
            if math.dist(a, b) < 1e-6 and abs(last - first) > math.pi:
                drawn.append(('circle', centre, radius))
            else:
                angle = lambda p: math.degrees(math.atan2(p[1] - centre[1], p[0] - centre[0]))
                start, end, middle = angle(a), angle(b), angle(at(curve, (first + last) / 2))
                counter = (middle - start) % 360 < (end - start) % 360   # the middle lies on the counter-clockwise way from start to end
                drawn.append(('arc', centre, radius, start, end) if counter else ('arc', centre, radius, end, start))
        else:
            sampler = GCPnts_QuasiUniformDeflection(curve, 1e-5)
            points = [at(curve, sampler.Parameter(i)) for i in range(1, sampler.NbPoints() + 1)]
            drawn += [('samples', points)] if keep_samples else [('line', p, q) for p, q in zip(points, points[1:])]
    for item in flat_layout(sheet):
        centre = _add(item['flat']['start'], _mul(bend_allowance(item['bend']) / 2, item['flat']['o']))
        ends = [0.0, item['bend']['width']]   # a closed corner's bend line stops at the corner, not at the end of the lengthened bend
        for corner in item['bend'].get('corners', []):
            ends[0 if corner['side'] < 0 else 1] = corner['at']
        drawn.append(('bend', flat(_add(centre, _mul(ends[0], item['flat']['d']))), flat(_add(centre, _mul(ends[1], item['flat']['d']))), _direction(item, sheet['normal']),
                      round(math.degrees(item['bend']['angle']), 3), round(item['bend']['radius'] * 1000, 3)))
    return drawn


def arc_points(centre, radius, start_deg, end_deg):
    """The points that bound an arc drawn counter-clockwise from start to end (degrees): its two ends and every quarter-turn point it passes."""
    sweep = (end_deg - start_deg) % 360 or 360
    points = [(centre[0] + radius * math.cos(math.radians(a)), centre[1] + radius * math.sin(math.radians(a))) for a in (start_deg, start_deg + sweep)]
    for quarter in (0, 90, 180, 270):
        if (quarter - start_deg) % 360 <= sweep:
            points.append((centre[0] + radius * math.cos(math.radians(quarter)), centre[1] + radius * math.sin(math.radians(quarter))))
    return points


def _extent(drawn):
    xs, ys = [], []
    for item in drawn:
        if item[0] in ('line', 'bend'):
            xs += [item[1][0], item[2][0]]
            ys += [item[1][1], item[2][1]]
        elif item[0] == 'arc':
            for x, y in arc_points(item[1], item[2], item[3], item[4]):
                xs.append(x)
                ys.append(y)
        else:
            xs += [item[1][0] - item[2], item[1][0] + item[2]]
            ys += [item[1][1] - item[2], item[1][1] + item[2]]
    return min(xs), min(ys), max(xs), max(ys)


def flat_dxf(meshes):
    """DXF of every sheet-metal part's flat pattern, side by side 20 mm apart: the cut outline and holes on CUT, bend
    centre lines on BEND_UP or BEND_DOWN (seen from the side the base flange's plane normal points to), the part's
    name on LABEL. Millimetres."""
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    dxf, cursor = _Dxf(), 0.0
    for label, mesh in parts:
        drawn = _flat_drawing(mesh)
        left, bottom, right, _ = _extent(drawn)
        move = lambda p: (p[0] - left + cursor, p[1] - bottom)
        for item in drawn:
            if item[0] == 'line':
                dxf.line('CUT', move(item[1]), move(item[2]))
            elif item[0] == 'circle':
                dxf.circle('CUT', move(item[1]), item[2])
            elif item[0] == 'arc':
                dxf.arc('CUT', move(item[1]), item[2], item[3], item[4])
            else:
                dxf.line('BEND_UP' if item[3] == 'up' else 'BEND_DOWN', move(item[1]), move(item[2]))
        dxf.text('LABEL', (cursor, -8.0), 4.0, label)
        cursor += right - left + 20.0
    return dxf.bytes()


# ---------------------------------------------------------------- moving a sheet
def _moved_swept(record, point, vector, fields):
    out = dict(record)
    flat = record.get('flat') or {}
    if 'polygon' in flat:
        out['flat'] = {**flat, 'polygon': [point(p) for p in flat['polygon']], 'vector': vector(flat['vector']),
                       **({'hole': [point(p) for p in flat['hole']]} if flat.get('hole') else {})}
    if record.get('path'):
        out['path'] = [{'points': [point(p) for p in piece['points']], 'centre': point(piece['centre']) if piece.get('centre') else None} for piece in record['path']]
        out['n'], out['o'] = vector(record['n']), vector(record['o'])
    if 'before' in record and fields is not None:
        out['before'] = {'op': 'transform', 'base': record['before'], **fields}
    return out


def moved(sheet, trsf, fields=None):
    """The sheet record after the solid is moved by an Open CASCADE transformation (`fields` are the transform spec's, for specs the record holds)."""
    from OCP.gp import gp_Pnt, gp_Vec

    def point(p):
        q = gp_Pnt(*p).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]

    def vector(v):
        q = gp_Vec(*v).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]
    out = {**sheet, 'origin': point(sheet['origin']), 'normal': vector(sheet['normal'])}
    if sheet.get('along'):
        out['along'] = vector(sheet['along'])
    out['bends'] = [{**b, 'start': point(b['start']), 'd': vector(b['d']), 'o': vector(b['o']), 'n': vector(b['n'])} for b in sheet['bends']]
    out['cuts'] = [{**c, 'tool': {'op': 'transform', 'base': c['tool'], **fields}} if 'tool' in c and fields is not None
                   else c if 'tool' in c else {**c, 'start': point(c['start']), 'end': point(c['end'])} for c in sheet.get('cuts') or []]
    if sheet.get('swept'):      # swept flanges (geometry_sheet_swept): their edge path and flat strip are points, the sheet before them a build spec
        out['swept'] = [_moved_swept(record, point, vector, fields) for record in sheet['swept']]
    if fields is not None:   # forms hold build specs in absolute coordinates: they move by the same transform
        out['forms'] = [{**form, 'fill': [{'op': 'transform', 'base': fill, **fields} for fill in form['fill']]} for form in sheet.get('forms') or []]
        if sheet.get('base_clip'):
            out['base_clip'] = {**sheet['base_clip'], 'shape': {'op': 'transform', 'base': sheet['base_clip']['shape'], **fields},
                                'point': point(sheet['base_clip']['point']), 'normal': vector(sheet['base_clip']['normal'])}
        if sheet.get('tabs'):
            out['tabs'] = [{**tab, 'piece': {'op': 'transform', 'base': tab['piece'], **fields}} for tab in sheet['tabs']]
        if sheet.get('flat_cuts'):
            out['flat_cuts'] = [{'op': 'transform', 'base': cut, **fields} for cut in sheet['flat_cuts']]
    return out
