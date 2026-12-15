"""Spot welds and clinch points along the edge of a flange (audit TR-038 and TR-061, 2026-12-13).

A click on the edge of the flange gives the line; the points stand `edgeDistance` in from it, `pitch` apart, centred on the edge. At each point the sheets are
measured along the line of the electrode: two or more must lie on each other there. A point is drawn as a thin round mark on the clicked sheet, so it shares no
volume with the sheets and adds no mass; the sheets are fused by it, not built up. It is a weld of the weld table, with the parts it joins, and its place is in
the table of points (a CSV for the robot or the press).
"""
from __future__ import annotations

import math

MARK = 0.0001      # metres: how high a mark stands on the sheet
GAP = 0.0001       # metres: sheets further apart than this are not on each other
KINDS = {'spot weld': ('spot', 'resistance welding'), 'clinch': ('clinch', 'clinching')}


def _flange(shape, edge, ends):
    """(normal out of the broad face beside the edge, the way into it from the edge)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _face_normal
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_weld_runs import _cross, _dot, _mul, _sub, _unit
    best = None
    for face in faces(shape):
        walk, beside = TopExp_Explorer(face, TopAbs_EDGE), False
        while walk.More() and not beside:
            beside = walk.Current().IsSame(edge)
            walk.Next()
        if not beside or BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
            continue
        measure = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, measure)
        if best is None or measure.Mass() > best[0]:
            centre = measure.CentreOfMass()
            best = measure.Mass(), _face_normal(face), [centre.X(), centre.Y(), centre.Z()]
    if best is None or best[1] is None:
        raise ValueError('The edge clicked has no flat face beside it: click a straight edge of a flange')
    into = _unit(_cross(best[1], _sub(ends[1], ends[0])))
    return list(best[1]), into if _dot(into, _sub(best[2], ends[0])) > 0 else _mul(-1.0, into)


def _stack(shapes, at, down):
    """[(from, to)] of each sheet the line from `at` goes through, as distances along `down`, nearest first."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from mtstudio.kernel.geometry_weld_runs import _add, _inside, _mul
    out = []
    for shape in shapes:
        finder = IntCurvesFace_ShapeIntersector()
        finder.Load(shape, 1e-7)
        finder.Perform(gp_Lin(gp_Pnt(*at), gp_Dir(*down)), -1e-4, 0.1)
        stops = sorted({round(finder.WParameter(k), 9) for k in range(1, finder.NbPnt() + 1)})
        out += [(low, high) for low, high in zip(stops, stops[1:]) if high - low > 1e-6 and _inside(shape, _add(at, _mul((low + high) / 2, down)))]
    return sorted(out)


def op_spot_welds(raw):
    from mtstudio.kernel.geometry_frame import _mm
    from mtstudio.kernel.geometry_kernel import _facing_of, _num, _point, native_solid
    from mtstudio.kernel.geometry_weld_runs import _add, _clicked_edge, _mul, _shape, _sub
    first, others = raw['solid'], [solid for solid in raw.get('others') or [] if solid is not None]
    if not others:
        raise ValueError('Click the other sheets the welds join (others)')
    kind = str(raw.get('kind') or 'spot weld').strip()
    if kind not in KINDS:
        raise ValueError(f'kind is one of {", ".join(KINDS)} (got {kind})')
    diameter, pitch = _num(raw.get('diameter', 0.005), 'diameter', positive=True), _num(raw.get('pitch', 0.03), 'pitch', positive=True)
    inset = _num(raw.get('edgeDistance', 0.01), 'edgeDistance', positive=True)
    count = int(_num(raw.get('count', 0), 'count', nonnegative=True))
    if inset < diameter / 2 or pitch < diameter:
        raise ValueError('The points overlap the edge or each other: edgeDistance is at least half the diameter and pitch at least the diameter')
    shape, point = _shape(first), list(_point(raw['edge'], 'edge'))
    hit = _clicked_edge(shape, point, _facing_of([raw['edge']]))
    if not hit or hit[2] > 1e-3:
        raise ValueError('Click a straight edge of the flange (edge)')
    edge, ends, _ = hit
    normal, into = _flange(shape, edge, ends)
    run = math.dist(*ends)
    along = _mul(1 / run, _sub(ends[1], ends[0]))
    room = run - 2 * inset      # the first and last points keep the same distance from the ends as from the edge
    most = int(math.floor(room / pitch + 1e-9)) + 1 if room > -1e-9 else 0
    if count > most or not most:
        raise ValueError(f'Only {most} point{"" if most == 1 else "s"} fit{"s" if most == 1 else ""} on this edge of {_mm(run)} mm at a pitch of {_mm(pitch)} mm, {_mm(inset)} mm from its ends')
    count = count or most
    begin = (run - (count - 1) * pitch) / 2
    shapes, marks = [shape, *(_shape(solid) for solid in others)], []
    for k in range(count):
        at = _add(ends[0], _mul(begin + k * pitch, along), _mul(inset, into))
        stack, depth, sheets = _stack(shapes, at, _mul(-1.0, normal)), 0.0, 0
        for low, high in stack:
            if low > depth + GAP:
                break
            depth, sheets = max(depth, high), sheets + 1
        if sheets < 2:
            gap = f': the next one is {_mm(stack[sheets][0] - depth)} mm away' if len(stack) > sheets > 0 else ''
            raise ValueError(f'Point {k + 1} of {count} has {sheets or "no"} sheet{"" if sheets == 1 else "s"} under it and needs two that touch{gap}. Change edgeDistance, pitch or count, or click the other sheet')
        mark = native_solid({'op': 'cylinder', 'start': at, 'end': _add(at, _mul(MARK, normal)), 'radius': diameter / 2})
        name, process = KINDS[kind]
        mark['properties'] = {'Weld type': name, 'Weld size': f'{_mm(diameter)} mm', 'Process': process, 'Weld depth': f'{depth * 1000:.2f} mm', 'Sheets joined': str(sheets)}
        marks.append(mark)
    return {'welds': marks, 'count': count}


def reach_of(shape, properties):
    """What a spot or clinch mark goes through, as a shape: the mark drawn out by its depth, so the sheets it joins are found; (shape, [centres of its two faces])."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _face_normal
    from mtstudio.kernel.geometry_surface_quality import faces
    flat, depth = [], float(str(properties.get('Weld depth') or '0').split()[0]) / 1000
    for face in faces(shape):
        if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
            measure = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, measure)
            centre = measure.CentreOfMass()
            flat.append((face, _face_normal(face), (centre.X(), centre.Y(), centre.Z())))
    if depth <= 0:      # another maker's spot weld that does not say how deep it goes: only what it touches is known
        return [(shape, centre, [-value for value in normal]) for _, normal, centre in flat]
    return [(BRepPrimAPI_MakePrism(face, gp_Vec(*(depth * 0.98 * value for value in normal))).Shape(), centre, normal) for face, normal, centre in flat]


def weld_points(meshes):
    """CSV: every spot weld and clinch point: its weld number, place on the sheet, the way into the sheets, diameter, depth and the parts it joins."""
    import csv
    import io
    from mtstudio.kernel.geometry_weld_lines import welds_of
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['point', 'weld', 'type', 'x_mm', 'y_mm', 'z_mm', 'into_x', 'into_y', 'into_z', 'diameter_mm', 'depth_mm', 'joins'])
    number = 0
    for weld in welds_of(meshes):
        if weld.get('place') is None:
            continue
        number += 1
        place, way = weld['place']
        writer.writerow([number, f"W{weld['number']}", weld['type'], *(f'{1000 * value:.3f}' for value in place), *(f'{value + 0.0:.4f}' for value in way), weld['size'].split()[0],
                         str(weld['properties'].get('Weld depth') or '').split(' ')[0], weld['joins']])
    if not number:
        raise ValueError('The model has no spot welds or clinch points: add some with Weldments > Spot welds')
    return out.getvalue().encode('utf-8')
