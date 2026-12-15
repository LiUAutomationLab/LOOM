"""Hidden-line projection helpers and the fabrication drawing sheet (SVG), from exact shapes.

Hidden-line removal is done by Open CASCADE (HLRBRep). Part drawings on ISO sheets are made by
`drawing_sheet` (layout) and `drawing_render` (SVG and PDF); this module keeps the fabrication sheet,
which `drawing_sheet` will absorb as the weldment/assembly drawing kinds.
"""
from mtstudio.kernel.occ_compat import occ_edge
from html import escape

# view -> (direction toward the viewer, view x-axis); view y comes out as +z (front/right) or +y (top)
VIEWS = {'front': ((0, -1, 0), (1, 0, 0)), 'top': ((0, 0, 1), (1, 0, 0)), 'right': ((1, 0, 0), (0, 1, 0))}


def _polylines(compound, deflection):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    lines = []
    if compound is None or compound.IsNull():
        return lines
    explorer = TopExp_Explorer(compound, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        sampler = GCPnts_QuasiUniformDeflection(curve, deflection)
        if sampler.IsDone() and sampler.NbPoints() >= 2:
            points = [sampler.Value(i) for i in range(1, sampler.NbPoints() + 1)]
            lines.append([(p.X(), p.Y()) for p in points])
        explorer.Next()
    return lines


def project(compound, view):
    """Visible and hidden polylines of one view, in view coordinates (metres)."""
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    normal, xdir = VIEWS[view]
    algo = HLRBRep_Algo()
    algo.Add(compound)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*xdir))))
    algo.Update()
    algo.Hide()
    hlr = HLRBRep_HLRToShape(algo)
    visible = [hlr.VCompound(), hlr.Rg1LineVCompound(), hlr.OutLineVCompound()]
    hidden = [hlr.HCompound(), hlr.Rg1LineHCompound(), hlr.OutLineHCompound()]
    return visible, hidden


def _extent(lines):
    xs = [p[0] for line in lines for p in line]
    ys = [p[1] for line in lines for p in line]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)


# ---------------------------------------------------------------- fabrication drawing sheet
SHEET_W, SHEET_H = 1188.0, 840.0   # an A3 landscape sheet at 1 px = 0.354 mm: 420 x 297 mm
TABLE_X = 800.0


def _fit(text, limit):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1] + '…'


def _arc_path(centre, radius, start_deg, end_deg, place):
    """An SVG arc through the flat drawing's counter-clockwise arc (start to end, degrees, y up)."""
    import math
    sweep = (end_deg - start_deg) % 360
    a0, a1 = math.radians(start_deg), math.radians(end_deg)
    x0, y0 = place((centre[0] + radius * math.cos(a0), centre[1] + radius * math.sin(a0)))
    x1, y1 = place((centre[0] + radius * math.cos(a1), centre[1] + radius * math.sin(a1)))
    r = radius * place((1, 0))[0] - radius * place((0, 0))[0]
    return f'M {x0:.2f} {y0:.2f} A {abs(r):.2f} {abs(r):.2f} 0 {1 if sweep > 180 else 0} 0 {x1:.2f} {y1:.2f}'


def weld_symbol(x, y, size, length=''):
    """A fillet-weld symbol (reference line, arrow, triangle on the arrow side, leg size to its left, length to its right) with its origin at the arrow tip's
    reference-line end; (x, y) is the left end of the reference line. Returns SVG."""
    return (f'<g class="weld-symbol" data-size="{escape(str(size))}"><line x1="{x + 14}" y1="{y}" x2="{x + 84}" y2="{y}" stroke="#111" stroke-width="1"/>'
            f'<line x1="{x + 14}" y1="{y}" x2="{x}" y2="{y + 12}" stroke="#111" stroke-width="1"/><polygon points="{x}.0,{y + 12} {x + 4},{y + 7} {x + 5.5},{y + 12.5}" fill="#111"/>'
            f'<polygon points="{x + 40},{y} {x + 40},{y + 9} {x + 49},{y + 9}" fill="none" stroke="#111" stroke-width="1"/>'
            f'<text x="{x + 36}" y="{y + 9}" text-anchor="end" font-size="9">{escape(str(size))}</text>'
            f'<text x="{x + 54}" y="{y + 9}" font-size="9">{escape(str(length))}</text></g>')


def fabrication_svg(meshes, compound, title, diagonal):
    """A fabrication drawing sheet (A3 landscape, third angle, millimetres): the front, top and right views with overall dimensions and a numbered balloon per
    bill-of-materials item, the BOM table, the frame cut list and weld summary when the model has frame members and welds, a flat pattern with its bend lines and
    bend notes for each sheet-metal part, and a title block."""
    import datetime
    import math
    from mtstudio.kernel.geometry_export import bom_groups, without_flats
    from mtstudio.kernel.geometry_sheet import _direction, _flat_drawing, _parts, flat_layout
    flats = _parts(meshes)
    meshes = without_flats(meshes)
    groups = bom_groups(meshes)
    margin = 20.0
    flat_height = 215.0 if flats else 0.0
    area = (margin + 40.0, margin + 10.0, TABLE_X - 20.0, SHEET_H - margin - 40.0 - flat_height)   # x0, y0, x1, y1 of the views
    deflection = max(diagonal * 0.0005, 1e-6)
    views = {}
    for name in VIEWS:
        visible, hidden = project(compound, name)
        views[name] = (sum((_polylines(c, deflection) for c in visible), []), sum((_polylines(c, deflection) for c in hidden), []))
    extents = {n: _extent(v[0] + v[1]) for n, v in views.items()}
    size = {n: (e[2] - e[0], e[3] - e[1]) for n, e in extents.items()}
    gap = max(size['front'][0], size['front'][1]) * 0.22 + 1e-9
    width_m, height_m = size['front'][0] + gap + size['right'][0], size['top'][1] + gap + size['front'][1]
    scale = min((area[2] - area[0] - 60) / width_m, (area[3] - area[1] - 50) / height_m) if width_m and height_m else 1.0
    left = area[0] + (area[2] - area[0] - width_m * scale) / 2
    bottom = area[3] - (area[3] - area[1] - height_m * scale) / 2
    origin = {'front': (0.0, 0.0), 'top': (0.0, size['front'][1] + gap), 'right': (size['front'][0] + gap, 0.0)}

    def place(name, point):
        e, o = extents[name], origin[name]
        return left + (o[0] + point[0] - e[0]) * scale, bottom - (o[1] + point[1] - e[1]) * scale

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SHEET_W:.0f} {SHEET_H:.0f}" width="{SHEET_W:.0f}" height="{SHEET_H:.0f}" font-family="Arial, sans-serif" font-size="11">',
           f'<rect width="100%" height="100%" fill="#ffffff"/><rect x="{margin / 2:.0f}" y="{margin / 2:.0f}" width="{SHEET_W - margin:.0f}" height="{SHEET_H - margin:.0f}" fill="none" stroke="#111" stroke-width="1.5"/>']
    for name, (visible, hidden) in views.items():
        for line in hidden:
            out.append('<polyline points="' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in (place(name, p) for p in line)) + '" fill="none" stroke="#999" stroke-width="0.4" stroke-dasharray="4 3"/>')
        for line in visible:
            out.append('<polyline points="' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in (place(name, p) for p in line)) + '" fill="none" stroke="#111" stroke-width="0.8"/>')
        e = extents[name]
        (x0, y0), (x1, y1) = place(name, (e[0], e[1])), place(name, (e[2], e[3]))
        out.append(f'<g stroke="#0b5cad" fill="#0b5cad" stroke-width="0.6"><line x1="{x0:.1f}" y1="{y0 + 14:.1f}" x2="{x1:.1f}" y2="{y0 + 14:.1f}"/>'
                   f'<line x1="{x0:.1f}" y1="{y0 + 8:.1f}" x2="{x0:.1f}" y2="{y0 + 20:.1f}"/><line x1="{x1:.1f}" y1="{y0 + 8:.1f}" x2="{x1:.1f}" y2="{y0 + 20:.1f}"/>'
                   f'<text x="{(x0 + x1) / 2:.1f}" y="{y0 + 28:.1f}" text-anchor="middle" stroke="none">{size[name][0] * 1000:.1f}</text>'
                   f'<line x1="{x1 + 14:.1f}" y1="{y0:.1f}" x2="{x1 + 14:.1f}" y2="{y1:.1f}"/><line x1="{x1 + 8:.1f}" y1="{y0:.1f}" x2="{x1 + 20:.1f}" y2="{y0:.1f}"/>'
                   f'<line x1="{x1 + 8:.1f}" y1="{y1:.1f}" x2="{x1 + 20:.1f}" y2="{y1:.1f}"/><text x="{x1 + 26:.1f}" y="{(y0 + y1) / 2:.1f}" stroke="none">{size[name][1] * 1000:.1f}</text></g>'
                   f'<text x="{x0:.1f}" y="{y1 - 6:.1f}" fill="#111" font-weight="bold">{name.upper()}</text>')
    # balloons in a column at the left of the front view, level with the part each numbers, spread so they do not touch
    pins = []
    for number, (key, row) in enumerate(groups[:40], 1):
        b = meshes[row['parts'][0]].get('bounds') or [0] * 6
        pins.append((number, place('front', ((b[0] + b[3]) / 2, (b[2] + b[5]) / 2))))
    placed, last = [], -1e9
    for number, (px, py) in sorted(pins, key=lambda item: item[1][1]):
        y = max(py, last + 25)
        placed.append((number, px, py, y))
        last = y
    over = placed[-1][3] - area[3] if placed else 0
    for number, px, py, y in placed:
        y -= max(over, 0)
        out.append(f'<g class="balloon" data-item="{number}"><line x1="{margin + 26:.1f}" y1="{y:.1f}" x2="{px:.1f}" y2="{py:.1f}" stroke="#555" stroke-width="0.6"/>'
                   f'<circle cx="{px:.1f}" cy="{py:.1f}" r="1.8" fill="#555"/><circle cx="{margin + 22:.1f}" cy="{y:.1f}" r="10" fill="#fff" stroke="#111" stroke-width="0.9"/>'
                   f'<text x="{margin + 22:.1f}" y="{y + 4:.1f}" text-anchor="middle" font-weight="bold">{number}</text></g>')
    # the BOM table
    y = margin + 8
    out.append(f'<text x="{TABLE_X}" y="{y + 10:.0f}" font-weight="bold" font-size="12">BILL OF MATERIALS</text>')
    y += 18
    columns = (('ITEM', 0, 30), ('QTY', 30, 30), ('PART', 62, 188), ('MATERIAL', 252, 84), ('KG', 338, 40))
    out.append(f'<rect x="{TABLE_X}" y="{y}" width="378" height="16" fill="#e8ecf0" stroke="#111" stroke-width="0.6"/>')
    for label, offset, _ in columns:
        out.append(f'<text x="{TABLE_X + offset + 4}" y="{y + 12}" font-weight="bold">{label}</text>')
    y += 16
    total_mass = 0.0
    for number, (key, row) in enumerate(groups[:34], 1):
        mesh = meshes[row['parts'][0]]
        part, description, _ = key[5]
        mass = row['volume'] * row['quantity'] * (row['density'] or 0.0)
        total_mass += mass
        label = part or f"{key[1] or key[0] or 'part'}"
        if description:
            label += f' - {description}'
        cells = (str(number), str(row['quantity']), _fit(label, 32), _fit(key[4] or '-', 14), f'{mass:.3g}' if mass else '')
        out.append(f'<rect x="{TABLE_X}" y="{y}" width="378" height="16" fill="none" stroke="#111" stroke-width="0.4"/>')
        for (label_, offset, _), text in zip(columns, cells):
            out.append(f'<text x="{TABLE_X + offset + 4}" y="{y + 12}">{escape(text)}</text>')
        y += 16
    if len(groups) > 34:
        out.append(f'<text x="{TABLE_X + 4}" y="{y + 12}" fill="#777">… and {len(groups) - 34} more lines (see the bill of materials file)</text>')
        y += 16
    out.append(f'<text x="{TABLE_X + 4}" y="{y + 14}" font-weight="bold">TOTAL {sum(r["quantity"] for _, r in groups)} parts · {total_mass:.4g} kg</text>')
    y += 26
    # frame cut list and weld summary
    from mtstudio.kernel.geometry_frame import plain_ends
    from mtstudio.kernel.same_shape import group_same
    members, welds = {}, {}
    for mesh in meshes:
        props = mesh.get('properties') or {}
        if 'Stock' in props and 'Cut length' in props:
            members.setdefault((props['Stock'], props['Cut length'], plain_ends(props.get('End cuts'))), []).append((mesh, mesh))
        if 'Weld size' in props:
            welds[(props['Weld size'], props.get('Weld length', ''), props.get('Process', ''))] = welds.get((props['Weld size'], props.get('Weld length', ''), props.get('Process', '')), 0) + 1
    if members:
        out.append(f'<text x="{TABLE_X}" y="{y}" font-weight="bold" font-size="12">CUT LIST</text>')
        y += 14
        lines = [(stock, length, f'{ends} ({how})' if how else ends, len(same)) for (stock, length, ends), alike in sorted(members.items()) for how, same in group_same(alike)]
        for stock, length, ends, count in lines[:14]:      # bars of one length with other end cuts are other parts (audit TR-022)
            out.append(f'<text x="{TABLE_X + 4}" y="{y}">{count} x {escape(_fit(stock, 28))}  {escape(length)}  {escape(ends)}</text>')
            y += 14
        y += 8
    if welds:
        out.append(f'<text x="{TABLE_X}" y="{y}" font-weight="bold" font-size="12">WELDS</text>')
        y += 14
        for (weld, length, process), count in sorted(welds.items())[:8]:
            out.append(weld_symbol(TABLE_X + 4, y + 6, weld, length))
            out.append(f'<text x="{TABLE_X + 92}" y="{y + 4}">{count} x {escape(process) or "weld"} · {escape(length)}</text>')
            y += 24
    # flat patterns
    if flats:
        cell = (TABLE_X - 20 - (margin + 10)) / min(len(flats), 3)
        top = SHEET_H - margin - 40 - flat_height + 22
        for column, (label, mesh) in enumerate(flats[:3]):
            drawn = _flat_drawing(mesh)
            xs = [p[0] for item in drawn for p in ((item[1], item[2]) if item[0] in ('line', 'bend') else (item[1],))]
            ys = [p[1] for item in drawn for p in ((item[1], item[2]) if item[0] in ('line', 'bend') else (item[1],))]
            radii = [item[2] for item in drawn if item[0] in ('circle', 'arc')] or [0.0]
            lo_x, hi_x, lo_y, hi_y = min(xs) - max(radii), max(xs) + max(radii), min(ys) - max(radii), max(ys) + max(radii)
            fit = min((cell - 40) / max(hi_x - lo_x, 1e-6), (flat_height - 80) / max(hi_y - lo_y, 1e-6))
            ox, oy = margin + 10 + column * cell + 20, top + 14

            def at(point, ox=ox, oy=oy, lo_x=lo_x, hi_y=hi_y, fit=fit):
                return ox + (point[0] - lo_x) * fit, oy + (hi_y - point[1]) * fit
            sheet = mesh['sheet']
            out.append(f'<g class="flat" data-part="{escape(label)}"><text x="{ox:.0f}" y="{top:.0f}" font-weight="bold" font-size="12">FLAT PATTERN · {escape(_fit(label, 26))}</text>')
            for item in drawn:
                if item[0] == 'line':
                    (x0, y0), (x1, y1) = at(item[1]), at(item[2])
                    out.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#111" stroke-width="0.8"/>')
                elif item[0] == 'circle':
                    cx, cy = at(item[1])
                    out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{item[2] * fit:.2f}" fill="none" stroke="#111" stroke-width="0.8"/>')
                elif item[0] == 'arc':
                    out.append(f'<path d="{_arc_path(item[1], item[2], item[3], item[4], at)}" fill="none" stroke="#111" stroke-width="0.8"/>')
                else:
                    (x0, y0), (x1, y1) = at(item[1]), at(item[2])
                    out.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="{"#1a7f37" if item[3] == "up" else "#c0392b"}" stroke-width="0.8" stroke-dasharray="8 3 2 3"/>')
            out.append(f'<text x="{ox:.0f}" y="{top + flat_height - 36:.0f}">{(hi_x - lo_x) * 1000:.1f} x {(hi_y - lo_y) * 1000:.1f} mm · {sheet["thickness"] * 1000:g} mm sheet</text>')
            notes = []
            for number, item in enumerate(flat_layout(sheet), 1):
                bend = item['bend']
                notes.append(f"{number}: {_direction(item, sheet['normal']).upper()} {math.degrees(bend['angle']):.0f}° R{bend['radius'] * 1000:g}")
            out.append(f'<text x="{ox:.0f}" y="{top + flat_height - 22:.0f}" fill="#444">{escape(_fit("  ".join(notes) or "no bends", int(cell / 6.2)))}</text>'
                       f'<text x="{ox:.0f}" y="{top + flat_height - 9:.0f}" fill="#777">bend lines: green up, red down (seen from the base flange normal)</text></g>')
    # title block
    bx, by = TABLE_X, SHEET_H - margin - 104
    materials = sorted({m.get('material') for m in meshes if m.get('material')})
    rows = (('TITLE', escape(_fit(title, 44))), ('MATERIAL', escape(_fit(', '.join(materials) or '-', 44))), ('MASS', f'{total_mass:.4g} kg' if total_mass else '-'),
            ('SCALE', f'1 : {1 / (scale / 1000):.3g}' if scale else '-'), ('DATE', datetime.date.today().isoformat()), ('SHEET', '1 of 1'))
    out.append(f'<rect x="{bx}" y="{by}" width="378" height="96" fill="none" stroke="#111" stroke-width="1.2"/>')
    for index, (label, text) in enumerate(rows):
        out.append(f'<line x1="{bx}" y1="{by + 16 * index:.0f}" x2="{bx + 378}" y2="{by + 16 * index:.0f}" stroke="#111" stroke-width="0.4"/>'
                   f'<text x="{bx + 4}" y="{by + 16 * index + 12:.0f}" fill="#555">{label}</text><text x="{bx + 74}" y="{by + 16 * index + 12:.0f}" font-weight="bold">{text}</text>')
    out.append(f'<text x="{margin + 6}" y="{SHEET_H - margin - 2:.0f}" fill="#555">Third-angle projection · dimensions in mm · hidden lines dashed</text></svg>')
    return '\n'.join(out).encode('utf-8')
