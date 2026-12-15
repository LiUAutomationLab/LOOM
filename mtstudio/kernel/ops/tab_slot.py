"""Tab and slot (docs/feature-gaps/CAD_TOOL_SWEEP.md, checked by hand), as the sheet-metal tab and slot of other CAD programs: two parts that
meet (the end face of one resting on the face of the other) get tabs on the first that pass through matching slots in the second, so they
locate each other for welding or for a slotted assembly. Sheet-metal parts stay sheet metal (audit TR-047, 2026-12-13): the tabs and slots are in the flat
pattern and the DXF, and flanges can be added afterwards. Tabs that would stand off the broad face of a sheet cannot be cut from its blank; that part is
then no longer sheet metal.

The joint is the planar face of `tabPart` that lies on `slotPart`. `count` tabs `width` wide are spaced evenly along its long side, as thick
as that face is narrow and as long as `slotPart` is thick there (or `length`); the slots are the tabs grown by `clearance`. Works for any two
solid parts that meet that way, not only sheet metal.
"""
from __future__ import annotations

import math


CORNERS = ('sharp', 'round', 'chamfer')


def _joint_face(tab, slot):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    best = None
    explorer = TopExp_Explorer(tab, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane:
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            centre = props.CentreOfMass()
            from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
            gap = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(centre).Vertex(), slot)
            if gap.IsDone() and gap.Value() < 1e-6:
                direction = surface.Plane().Axis().Direction()
                normal = [direction.X(), direction.Y(), direction.Z()]
                if face.Orientation() == TopAbs_REVERSED:
                    normal = [-c for c in normal]
                if best is None or props.Mass() > best[3]:
                    best = (face, [centre.X(), centre.Y(), centre.Z()], normal, props.Mass())
        explorer.Next()
    if best is None:
        raise ValueError('Tab and slot: no flat face of the tab part rests on the slot part (they must touch face to face)')
    return best


def _as_sheet(result, solid, spec, boxes=None):
    """The sheet record after the tabs were added or the slots cut (None: the tabs stand off the sheet's broad face)."""
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_sheet_joined import panel_holding, with_tab
    sheet = solid['sheet']
    if sheet.get('curved') or sheet.get('swept') or sheet.get('flat'):
        return sheet
    pieces = [_piece(spec, box) for box in (boxes or _boxes(spec, shape_of({'build': spec['tab']}), shape_of({'build': spec['slot']})))]
    if spec['side'] == 'slot':      # remembered as their shapes: they are unrolled where they cross a bend
        return {**sheet, 'cuts': [*(sheet.get('cuts') or []), *({'tool': piece, 'after': len(sheet['bends'])} for piece in pieces)]}
    for piece in pieces:
        panel = panel_holding(sheet, shape_of({'build': piece}))
        if panel is None:
            return None
        sheet = with_tab(sheet, panel, piece)
    return sheet


def _corners(raw):
    """The corners that were asked for (audit TR-046): nothing for sharp ones, as they always were."""
    from mtstudio.kernel.geometry_kernel import _num
    kind = str(raw.get('corners') or 'sharp').strip()
    if kind not in CORNERS:
        raise ValueError(f'corners is one of {", ".join(CORNERS)} (got {kind})')
    size, relief = (_num(raw.get(key) or 0.0, key, nonnegative=True) for key in ('cornerSize', 'slotRelief'))
    if kind != 'sharp' and not size:
        raise ValueError(f'{kind} corners need a size: set cornerSize')
    return {**({'corners': kind, 'cornerSize': size} if kind != 'sharp' else {}), **({'slotRelief': relief} if relief else {})}


def _piece(s, box):
    """One tab or one slot as a build spec: a plain box, a tab with its two free corners cut or rounded, or a slot with a round hole at each corner."""
    if s['side'] == 'tab' and s.get('corners'):
        return {'op': 'p36_tab', **box, 'corners': s['corners'], 'cornerSize': s['cornerSize']}
    if s['side'] == 'slot' and s.get('slotRelief'):
        return {'op': 'p36_slot', **box, 'relief': s['slotRelief']}
    return {'op': 'sheet_strip', **box}


def make_tab(s):
    """A tab with its two free corners chamfered or rounded, in the plane of its width and length."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_sheet import _add, _mul
    wide, long, size = math.hypot(*s['width']), math.hypot(*s['length']), s['cornerSize']
    if 2 * size > wide + 1e-9 or size > long + 1e-9:
        raise ValueError(f'Tab and slot: a corner of {1000 * size:g} mm does not fit a tab {1000 * wide:g} mm wide and {1000 * long:g} mm long')
    u, v = _mul(1 / wide, s['width']), _mul(1 / long, s['length'])
    at = lambda a, b: _add(s['corner'], _mul(a, u), _mul(b, v))
    middle = size * (1 - math.sqrt(0.5))
    pieces = [(at(0, 0), None, at(wide, 0)), (at(wide, 0), None, at(wide, long - size)), (at(wide, long - size), at(wide - middle, long - middle), at(wide - size, long)),
              (at(wide - size, long), None, at(size, long)), (at(size, long), at(middle, long - middle), at(0, long - size)), (at(0, long - size), None, at(0, 0))]
    wire = BRepBuilderAPI_MakeWire()
    for a, m, b in pieces:
        if math.dist(a, b) < 1e-9:
            continue
        if m is not None and s['corners'] == 'round':
            wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b)).Value()).Edge())
        else:
            wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge())
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Vec(*s['thickness'])).Shape()


def make_slot(s):
    """A slot with a round hole on each of its four corners, so that a round cutter leaves room for the square corners of the tab."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_hardware import _cylinder
    from mtstudio.kernel.geometry_sheet import _add, _mul, make_strip
    long, shape = math.hypot(*s['length']), make_strip(s)
    if 2 * s['relief'] > min(math.hypot(*s['width']), math.hypot(*s['thickness'])) + 1e-9:
        raise ValueError(f"Tab and slot: two corner holes of {2000 * s['relief']:g} mm meet in a slot {1000 * min(math.hypot(*s['width']), math.hypot(*s['thickness'])):g} mm wide: make slotRelief smaller")
    for a in (0, 1):
        for b in (0, 1):
            shape = _boolean_shape('union', shape, _cylinder(_add(s['corner'], _mul(a, s['width']), _mul(b, s['thickness'])), _mul(1 / long, s['length']), 0.0, long, s['relief']))
    return shape


def _layout(raw, count):
    """The spacing that was asked for (audit TR-046): nothing when the tabs are spread evenly, as they always were."""
    from mtstudio.kernel.geometry_kernel import _num
    asked = {key: _num(raw.get(key) or 0.0, key, nonnegative=True) for key in ('pitch', 'endDistance')}
    skip = sorted({int(value) for value in raw.get('skip') or []})
    if any(not 1 <= number <= count for number in skip):
        raise ValueError(f'skip names tabs by number, 1 to {count}: got {", ".join(str(number) for number in skip)}')
    if len(skip) == count:
        raise ValueError('skip leaves no tab')
    return {**{key: value for key, value in asked.items() if value}, **({'skip': skip} if skip else {}), **({'otherEnd': True} if raw.get('otherEnd') is True else {})}


def _middles(s, longest):
    """Where the middle of each tab lies along the joint, from its middle: spread evenly; `endDistance` from both ends with the rest even between; or one every
    `pitch`, centred, or from `endDistance` at one end. Skipped tabs leave their places empty."""
    count, width, pitch, margin = s['count'], s['width'], s.get('pitch', 0.0), s.get('endDistance', 0.0)
    if not pitch and not margin:
        places = [(k + 0.5) / count * longest - longest / 2 for k in range(count)]
    else:
        if not pitch:
            pitch = (longest - 2 * margin - width) / (count - 1) if count > 1 else 0.0
        first = margin + width / 2 - longest / 2 if margin else -(count - 1) * pitch / 2
        places = [first + k * pitch for k in range(count)]
        if (count > 1 and pitch <= width) or places[-1] + width / 2 > longest / 2 + 1e-9 or places[0] - width / 2 < -longest / 2 - 1e-9:
            raise ValueError(f'Tab and slot: {count} tabs of {1000 * width:g} mm at this spacing do not fit on a joint {1000 * longest:g} mm long without meeting')
    if s.get('otherEnd'):
        places = [-place for place in places]
    return [place for k, place in enumerate(places, 1) if k not in (s.get('skip') or ())]


def op_tab_and_slot(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
    count = int(round(_num(raw.get('count') or 2, 'count', positive=True)))
    spec = {'op': 'p36_tab_slot', 'tab': spec_of(raw['tabPart']), 'slot': spec_of(raw['slotPart']), 'count': count,
            'width': _num(raw.get('width') or 0.01, 'width', positive=True), 'length': _num(raw.get('length') or 0.0, 'length', nonnegative=True),
            'clearance': _num(raw.get('clearance') or 0.0002, 'clearance', nonnegative=True)}
    spec.update(_layout(raw, count))
    spec.update(_corners(raw))
    out = {}
    for port, side in (('tabPart', 'tab'), ('slotPart', 'slot')):
        result = _carry(native_solid({**spec, 'side': side}), raw[port])      # its material, name and properties stay too
        if isinstance(raw[port].get('sheet'), dict):
            sheet = _as_sheet(result, raw[port], {**spec, 'side': side})
            result.pop('sheet', None)
            if sheet is not None:
                result['sheet'] = sheet
        out[port] = result
    return out


def _boxes(s, tab, slot):
    """The tabs (side tab) or the slots, the tabs grown by the clearance (side slot), each as the corner and three edges of a box."""
    import numpy as np
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.occ_compat import occ_edge
    face, centre, normal, _ = _joint_face(tab, slot)
    n = np.asarray(normal, float)
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    inside = BRepClass3d_SolidClassifier(tab, gp_Pnt(*(np.asarray(centre) + n * 1e-5)), 1e-7)
    if inside.State() == TopAbs_IN:          # the face's own orientation is not to be trusted: n must point out of the tab part, into the slot part
        n = -n
    # the joint face's long side: its longest straight edge
    longest, along = 0.0, None
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
        vec = np.array([b.X() - a.X(), b.Y() - a.Y(), b.Z() - a.Z()])
        if np.linalg.norm(vec) > longest:
            longest, along = float(np.linalg.norm(vec)), vec / np.linalg.norm(vec)
        explorer.Next()
    across = np.cross(n, along)
    # the face's narrow size across it (the tab thickness), from its edges' extent across
    extents = []
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        for u in (curve.FirstParameter(), curve.LastParameter()):
            p = curve.Value(u)
            extents.append(np.dot(np.array([p.X(), p.Y(), p.Z()]) - np.asarray(centre), across))
        explorer.Next()
    thickness = max(extents) - min(extents)
    length = s['length']
    if length <= 0:
        ray = IntCurvesFace_ShapeIntersector()
        ray.Load(slot, 1e-7)
        ray.Perform(gp_Lin(gp_Pnt(*centre), gp_Dir(*n)), 0.0, 1e6)
        # the joint face lies on the slot part's face, so the ray's first hit is that face itself: the thickness is the next one through it
        depths = sorted(ray.WParameter(i) for i in range(1, ray.NbPnt() + 1) if ray.WParameter(i) > 1e-5)
        if not depths:
            raise ValueError('Tab and slot: the slot part is not behind the joint face')
        length = depths[0]
    width = s['width']
    if s['count'] * width >= longest:
        raise ValueError('Tab and slot: the tabs do not fit along the joint; fewer or narrower tabs')

    grow = 0.0 if s['side'] == 'tab' else s['clearance']
    boxes = []
    if max(along, key=abs) < 0 and (s.get('pitch') or s.get('endDistance') or s.get('skip')):      # tab 1 is at the low end of x, y or z, whichever way the edge was drawn
        along, across = -along, -across
    for offset in _middles(s, longest):
        corner = np.asarray(centre) + along * (offset - width / 2 - grow) - across * (thickness / 2 + grow) - n * grow
        boxes.append({'corner': [float(c) for c in corner], 'width': [float(c) for c in along * (width + 2 * grow)],
                      'thickness': [float(c) for c in across * (thickness + 2 * grow)], 'length': [float(c) for c in n * (length + 2 * grow)]})
    return boxes


def make_tab_slot(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    tab, slot = build_shape(s['tab']), build_shape(s['slot'])
    result = tab if s['side'] == 'tab' else slot
    for tool in (build_shape(_piece(s, box)) for box in _boxes(s, tab, slot)):
        result = _boolean_shape('union' if s['side'] == 'tab' else 'difference', result, tool)      # one face with its tab: no seam for the laser to cut along
    return _single_solid(result, 'Tab and slot')


def op_tabs_and_slots_at_points(raw):
    """The tabs or the slots of one part, placed by points (gap audit TR-048): what the joint of an assembly leaves in a part file."""
    import numpy as np
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
    side = {'tabs': 'tab', 'slots': 'slot'}.get(str(raw.get('kind') or 'tabs').strip())
    if side is None:
        raise ValueError(f"kind is tabs or slots (got {raw.get('kind')})")
    middles = [np.asarray(point['coordinates'], float) for point in raw['at']]
    if not middles:
        raise ValueError('Give at least one point for a tab or a slot (at)')
    size = {key: _num(raw[key], key, positive=True) for key in ('width', 'thickness', 'length')}
    along, out = (np.asarray(raw[key]['coordinates'], float) - middles[0] for key in ('along', 'out'))
    if min(np.linalg.norm(along), np.linalg.norm(out)) < 1e-9:
        raise ValueError('along and out are points away from the first tab: one along the joint, one straight out of the part')
    along, out = along / np.linalg.norm(along), out / np.linalg.norm(out)
    if abs(float(np.dot(along, out))) > 1e-5:
        raise ValueError(f'along and out must be square to each other as seen from the first tab (they are at {np.degrees(np.arccos(float(np.dot(along, out)))):.1f} degrees)')
    across, corners = np.cross(out, along), _corners(raw)
    boxes = [{'corner': [float(c) for c in middle - along * size['width'] / 2 - across * size['thickness'] / 2], 'width': [float(c) for c in along * size['width']],
              'thickness': [float(c) for c in across * size['thickness']], 'length': [float(c) for c in out * size['length']]} for middle in middles]
    spec = {'side': side, **corners}
    result = _carry(native_solid({'op': 'p36_tabs_at_points', 'base': spec_of(raw['solid']), 'side': side, 'pieces': [_piece(spec, box) for box in boxes]}), raw['solid'])
    if isinstance(raw['solid'].get('sheet'), dict):
        sheet = _as_sheet(result, raw['solid'], spec, boxes)
        result.pop('sheet', None)
        if sheet is not None:
            result['sheet'] = sheet
    return result


def make_tabs_at_points(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, _volume, build_shape
    result = build_shape(s['base'])
    for number, piece in enumerate(s['pieces'], 1):
        was, result = _volume(result), _boolean_shape('union' if s['side'] == 'tab' else 'difference', result, build_shape(piece))
        if abs(_volume(result) - was) < 1e-15:
            raise ValueError(f"{'Tab' if s['side'] == 'tab' else 'Slot'} {number} does not change the part: its point is not on it")
    return _single_solid(result, 'Tabs and slots at points')


KERNEL_OPS = {
    'tabsAndSlotsAtPoints': ({'solid': 'Solid', 'kind': 'String', 'at': 'List<Point>', 'along': 'Point', 'out': 'Point', 'width': 'Length', 'thickness': 'Length', 'length': 'Length',
                              'corners': 'String', 'cornerSize': 'Length', 'slotRelief': 'Length'}, {'solid': 'Solid'},
                             {k: 'inputs.' + k for k in ('solid', 'kind', 'at', 'along', 'out', 'width', 'thickness', 'length', 'corners', 'cornerSize', 'slotRelief')},
                             op_tabs_and_slots_at_points, 'The tabs or the slots of one part, at points'),
    'tabAndSlot': ({'tabPart': 'Solid', 'slotPart': 'Solid', 'count': 'Integer', 'width': 'Length', 'length': 'Length', 'clearance': 'Length',
                    'pitch': 'Length', 'endDistance': 'Length', 'skip': 'List<Integer>', 'otherEnd': 'Boolean', 'corners': 'String', 'cornerSize': 'Length', 'slotRelief': 'Length'},
                   {'tabPart': 'Solid', 'slotPart': 'Solid'}, {k: 'inputs.' + k for k in ('tabPart', 'slotPart', 'count', 'width', 'length', 'clearance', 'pitch', 'endDistance', 'skip', 'otherEnd', 'corners', 'cornerSize', 'slotRelief')},
                   op_tab_and_slot, 'Tabs on one part through matching slots in the part it rests on'),
}

BUILDERS = {'p36_tabs_at_points': make_tabs_at_points, 'p36_tab_slot': make_tab_slot, 'p36_tab': make_tab, 'p36_slot': make_slot}
