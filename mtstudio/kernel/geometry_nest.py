"""Nesting: the flat patterns of a model's sheet-metal parts packed onto stock sheets.

Two modes. `free` (the default) nests the real outlines: each part is turned through a set of angles, drawn onto a grid with its holes left empty, and
placed bottom-left at the first spot where it touches nothing already on the sheet and keeps a gap to it, so a small part can sit inside another part's
cut-out and a long part can lie at an angle. `rect` places each part by its bounding rectangle in shelves (quarter turns only): faster and tidy, but it
wastes the room between irregular outlines. Parts that differ in thickness or material go on different sheets. A part can carry a `Sheet size` property
("1000 x 2000", millimetres) to choose its stock; the default is 1250 x 2500 mm. The grid is at most about 4 mm, plus a margin of one cell, so a nest is a
cutting layout to check, not a certified one: keep the gap at 5 mm or more.
"""
from __future__ import annotations

import math

import numpy as np

DEFAULT_SHEET = (1250.0, 2500.0)
GAP = 5.0
ANGLES = (0.0, 90.0, 180.0, 270.0, 45.0, 135.0, 225.0, 315.0)


def _sheet_size(mesh):
    text = str((mesh.get('properties') or {}).get('Sheet size', '')).lower().replace('mm', '').replace('x', ' ').split()
    try:
        return (float(text[0]), float(text[1])) if len(text) >= 2 else DEFAULT_SHEET
    except ValueError:
        raise ValueError(f"Sheet size must look like '1000 x 2000' (millimetres), not {mesh['properties']['Sheet size']!r}")


def _extent(drawn):
    from mtstudio.kernel.geometry_sheet import _extent as sheet_extent      # one rule for both: an arc bounds only the part of its circle it covers
    return sheet_extent(drawn)


# ---------------------------------------------------------------- outlines
def _arc_points(a, m, b, step_degrees=6.0):
    """Points along the arc from a through m to b."""
    ax, ay, mx, my, bx, by = *a, *m, *b
    d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
    if abs(d) < 1e-12:
        return [a, b]
    ux = ((ax * ax + ay * ay) * (my - by) + (mx * mx + my * my) * (by - ay) + (bx * bx + by * by) * (ay - my)) / d
    uy = ((ax * ax + ay * ay) * (bx - mx) + (mx * mx + my * my) * (ax - bx) + (bx * bx + by * by) * (mx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0, am, a1 = (math.atan2(p[1] - uy, p[0] - ux) for p in (a, m, b))
    sweep = (a1 - a0) % (2 * math.pi)
    if (am - a0) % (2 * math.pi) > sweep:   # the middle point is on the other way round: the arc runs clockwise
        sweep -= 2 * math.pi
    count = max(2, int(abs(math.degrees(sweep)) / step_degrees) + 1)
    return [(ux + r * math.cos(a0 + sweep * k / count), uy + r * math.sin(a0 + sweep * k / count)) for k in range(count + 1)]


def part_loops(drawn):
    """The closed outlines of a drawn flat pattern as lists of points (millimetres): the outer loop and its holes, or None if they cannot be closed."""
    from mtstudio.kernel.geometry_dxf import chain_loops
    segments = []
    for item in drawn:
        if item[0] == 'line':
            segments.append(('line', tuple(item[1]), tuple(item[2])))
        elif item[0] == 'circle':
            segments.append(('circle', tuple(item[1]), item[2]))
        elif item[0] == 'arc':
            centre, r, start, end = item[1], item[2], math.radians(item[3]), math.radians(item[4])
            sweep = (end - start) % (2 * math.pi)
            point = lambda t: (centre[0] + r * math.cos(t), centre[1] + r * math.sin(t))
            segments.append(('arc', point(start), point(start + sweep / 2), point(start + sweep)))
    try:
        loops = chain_loops(segments, 1e-3)
    except ValueError:
        return None
    polygons = []
    for loop in loops:
        points = []
        for s in loop:
            if s[0] == 'circle':
                (cx, cy), r = s[1], s[2]
                points += [(cx + r * math.cos(2 * math.pi * k / 48), cy + r * math.sin(2 * math.pi * k / 48)) for k in range(48)]
            elif s[0] == 'line':
                points.append(s[1])
            else:
                points += _arc_points(s[1], s[2], s[3])[:-1]
        polygons.append(points)
    return polygons or None


def _area(points):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2


def net_area(loops, fallback):
    """The material area: the largest loop less every other (a hole)."""
    if not loops:
        return fallback
    areas = sorted((_area(p) for p in loops), reverse=True)
    return areas[0] - sum(areas[1:])


def parts_to_nest(meshes):
    from mtstudio.kernel.geometry_sheet import _flat_drawing, _parts
    found = []
    for label, mesh in _parts(meshes):
        drawn = _flat_drawing(mesh)
        x0, y0, x1, y1 = _extent(drawn)
        sheet = mesh['sheet']
        loops = part_loops(drawn)
        found.append({'label': label, 'drawn': drawn, 'origin': (x0, y0), 'width': x1 - x0, 'height': y1 - y0, 'loops': loops,
                      'area': net_area(loops, (x1 - x0) * (y1 - y0)),
                      'stock': (round(sheet['thickness'] * 1000, 4), str(mesh.get('material') or ''), _sheet_size(mesh))})
    for index, mesh in enumerate(meshes):   # a plate that is not sheet metal but carries its Stock size (Fabricate > StockSize): nested as that rectangle
        stock = _stock_of(mesh)
        if stock is None or isinstance(mesh.get('sheet'), dict):
            continue
        length, width, thickness = stock
        drawn = [('line', a, b) for a, b in zip(((0, 0), (length, 0), (length, width), (0, width)), ((length, 0), (length, width), (0, width), (0, 0)))]
        found.append({'label': str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}'), 'drawn': drawn, 'origin': (0.0, 0.0), 'width': length,
                      'height': width, 'loops': part_loops(drawn), 'area': length * width,
                      'stock': (round(thickness, 4), str(mesh.get('material') or ''), _sheet_size(mesh))})
    if not found:
        raise ValueError('The model has no sheet-metal parts to nest: start one with Sheet Metal > Base flange')
    return found


def _stock_of(mesh):
    """(length, width, thickness) in mm from a part's Stock size property, or None."""
    text = str((mesh.get('properties') or {}).get('Stock size', '')).lower().replace('mm', '').replace('x', ' ').split()
    try:
        return tuple(float(v) for v in text[:3]) if len(text) >= 3 else None
    except ValueError:
        return None


# ---------------------------------------------------------------- free-form nesting
def _rotated(loops, angle_degrees, origin):
    """The loops turned by an angle about the part's own corner, then shifted so their lowest-left point is the origin: (points, width, height, shift)."""
    c, s = math.cos(math.radians(angle_degrees)), math.sin(math.radians(angle_degrees))
    turned = [[((x - origin[0]) * c - (y - origin[1]) * s, (x - origin[0]) * s + (y - origin[1]) * c) for x, y in loop] for loop in loops]
    xs = [p[0] for loop in turned for p in loop]
    ys = [p[1] for loop in turned for p in loop]
    low = (min(xs), min(ys))
    return [[(x - low[0], y - low[1]) for x, y in loop] for loop in turned], max(xs) - low[0], max(ys) - low[1], low


def _rasterise(loops, cell, width, height):
    """A boolean grid, True where the material is (even-odd over all the loops, so cut-outs stay empty), sampled at cell centres."""
    columns, rows = int(math.ceil(width / cell)) + 1, int(math.ceil(height / cell)) + 1
    grid = np.zeros((rows, columns), dtype=bool)
    edges = [(a, b) for loop in loops for a, b in zip(loop, loop[1:] + loop[:1]) if a[1] != b[1]]
    if not edges:
        return grid
    ax = np.array([e[0][0] for e in edges])
    ay = np.array([e[0][1] for e in edges])
    bx = np.array([e[1][0] for e in edges])
    by = np.array([e[1][1] for e in edges])
    low, high = np.minimum(ay, by), np.maximum(ay, by)
    centres = (np.arange(columns) + 0.5) * cell
    for row in range(rows):
        y = (row + 0.5) * cell
        live = (low <= y) & (y < high)
        if not live.any():
            continue
        xs = np.sort(ax[live] + (y - ay[live]) * (bx[live] - ax[live]) / (by[live] - ay[live]))
        for start, end in zip(xs[0::2], xs[1::2]):
            grid[row, (centres >= start) & (centres <= end)] = True
    return grid


def _dilate(grid, cells):
    """The grid grown by `cells` in every direction (a square reach)."""
    result = grid
    for _ in range(max(0, int(cells))):
        grown = result.copy()
        grown[1:, :] |= result[:-1, :]
        grown[:-1, :] |= result[1:, :]
        step = grown.copy()
        step[:, 1:] |= grown[:, :-1]
        step[:, :-1] |= grown[:, 1:]
        result = step
    return result


def _fast_len(n):
    """The smallest length of at least n whose only prime factors are 2, 3 and 5, the lengths an FFT handles fastest."""
    while True:
        rest = n
        for prime in (2, 3, 5):
            while rest % prime == 0:
                rest //= prime
        if rest == 1:
            return n
        n += 1


class _Spectra:
    """A few recently used mask spectra (one is a 1-2 MB complex array on a full sheet), found again by the mask they came from."""

    def __init__(self, limit=24):
        self.limit, self.items = limit, {}

    def get(self, key):
        value = self.items.pop(key, None)
        if value is not None:
            self.items[key] = value      # most recently used last
        return value

    def put(self, key, value):
        self.items[key] = value
        while len(self.items) > self.limit:
            self.items.pop(next(iter(self.items)))


def _collisions(occupied, mask, sheet=None, spectra=None, mask_key=None):
    """For every position of the mask's corner inside the sheet grid, how many occupied cells it would cover (a cross-correlation by FFT).

    The transforms are one size for a whole sheet, rows x columns rounded up to a fast length: positions where the mask fits never reach
    past the grid, so nothing wraps into the part of the answer that is kept. That lets the sheet's own transform be kept in `sheet` until a
    part is stamped onto it, and a mask's in `spectra` under `mask_key`, instead of three transforms for every angle of every part."""
    rows, columns = occupied.shape
    h, w = mask.shape
    if h > rows or w > columns:
        return None
    size = (_fast_len(rows), _fast_len(columns))
    held = sheet.get('fft') if sheet is not None else None
    if held is None or held[0] != size:
        held = (size, np.fft.rfft2(occupied.astype(float), size))
        if sheet is not None:
            sheet['fft'] = held
    spectrum = spectra.get((mask_key, size)) if spectra is not None and mask_key is not None else None
    if spectrum is None:
        spectrum = np.conj(np.fft.rfft2(mask.astype(float), size))
        if spectra is not None and mask_key is not None:
            spectra.put((mask_key, size), spectrum)
    return np.fft.irfft2(held[1] * spectrum, size)[:rows - h + 1, :columns - w + 1]


class _Shapes:
    """What nesting derives from a part and an angle (turned outline, its mask on the grid), kept for the whole nest: the copies of a part
    in a model have the same outline, and every sheet tried and every later copy asks again. Found by the outline, not by the part object."""

    def __init__(self):
        self.keys, self.shapes, self.spectra = {}, {}, _Spectra()

    def key(self, part):
        found = self.keys.get(id(part))      # the parts stay alive for the whole nest, so their ids are stable
        if found is None:
            found = self.keys[id(part)] = (repr(part['loops']), tuple(part['origin']))
        return found

    def shape(self, part, angle, cell):
        key = (self.key(part), angle, cell)
        found = self.shapes.get(key)
        if found is None:
            loops, width, height, low = _rotated(part['loops'], angle, part['origin'])
            found = self.shapes[key] = (_dilate(_rasterise(loops, cell, width, height), 1), width, height, low)
        return key, found


def _stamp(grid, mask, row, column, grow=0):
    """Mark the mask's cells (grown by `grow` cells all round, which reaches past the mask's own edges) as occupied, clipped to the grid."""
    if grow:
        mask = _dilate(np.pad(mask, grow), grow)
        row, column = row - grow, column - grow
    top, left = max(row, 0), max(column, 0)
    bottom, right = min(row + mask.shape[0], grid.shape[0]), min(column + mask.shape[1], grid.shape[1])
    if bottom > top and right > left:
        grid[top:bottom, left:right] |= mask[top - row:bottom - row, left - column:right - column]


def _new_sheet(stock, cell):
    width, height = stock[2]
    grid = np.zeros((int(math.ceil(height / cell)), int(math.ceil(width / cell))), dtype=bool)
    border = int(math.ceil(GAP / cell))
    grid[:border, :] = True
    grid[-border:, :] = True
    grid[:, :border] = True
    grid[:, -border:] = True
    return {'stock': stock, 'parts': [], 'grid': grid, 'used': 0.0, 'cell': cell}


def _place_free(sheet, part, angles, shapes=None):
    shapes = shapes or _Shapes()
    cell = sheet['cell']
    best = None
    for angle in angles:
        mask_key, (mask, width, height, low) = shapes.shape(part, angle, cell)
        hits = _collisions(sheet['grid'], mask, sheet, shapes.spectra, mask_key)
        if hits is None:
            continue
        free = hits < 0.5
        free_rows = free.any(axis=1)
        if not free_rows.any():
            continue
        # the lowest top edge first, then the leftmost: the mask's height is the same everywhere, so that is the first row with a free
        # cell, and the first free cell in it (no list of every free position to sort)
        row = int(free_rows.argmax())
        column = int(free[row].argmax())
        key = (row + mask.shape[0], column)
        if best is None or key < best[0]:
            best = (key, angle, mask, row, column, low, width, height)
    if best is None:
        return False
    _, angle, mask, row, column, low, width, height = best
    _stamp(sheet['grid'], mask, row, column, int(math.ceil(GAP / cell)))
    sheet['fft'] = None      # the grid changed: its kept transform is out of date
    sheet['parts'].append({'label': part['label'], 'x': column * cell, 'y': row * cell, 'angle': angle, 'part': part, 'w': width, 'h': height, 'low': low, 'turned': False})
    sheet['used'] += part['area']
    return True


def nest_free(parts, angles=ANGLES):
    sheets = []
    shapes = _Shapes()      # shared by every sheet and every copy of a part in this nest
    for part in sorted(parts, key=lambda p: -p['area']):
        if not part['loops']:
            raise ValueError(f"{part['label']}: its outline does not close, so it cannot be nested free-form")
        placed = False
        for sheet in sheets:
            if sheet['stock'] == part['stock'] and _place_free(sheet, part, angles, shapes):
                placed = True
                break
        if not placed:
            size = part['stock'][2]
            cell = max(1.0, min(size) / 300)
            sheet = _new_sheet(part['stock'], cell)
            sheets.append(sheet)
            if not _place_free(sheet, part, angles, shapes):
                sheets.pop()
                raise ValueError(f"{part['label']} ({part['width']:.0f} x {part['height']:.0f} mm) does not fit on a {size[0]:g} x {size[1]:g} mm sheet")
    return sheets


# ---------------------------------------------------------------- rectangular nesting
def nest_rect(parts):
    sheets = []
    for part in sorted(parts, key=lambda p: -max(p['width'], p['height'])):
        width, height = part['width'], part['height']
        placed = False
        for sheet in sheets:
            if sheet['stock'] == part['stock'] and _place_rect(sheet, part, width, height):
                placed = True
                break
        if not placed:
            size = part['stock'][2]
            if not (width + 2 * GAP <= size[0] and height + 2 * GAP <= size[1] or height + 2 * GAP <= size[0] and width + 2 * GAP <= size[1]):
                raise ValueError(f"{part['label']} ({width:.0f} x {height:.0f} mm) does not fit on a {size[0]:g} x {size[1]:g} mm sheet")
            sheet = {'stock': part['stock'], 'parts': [], 'shelves': [], 'used': 0.0}
            sheets.append(sheet)
            _place_rect(sheet, part, width, height)
    return sheets


def _place_rect(sheet, part, width, height):
    sheet_width, sheet_height = sheet['stock'][2]
    for turned in (False, True):
        w, h = (height, width) if turned else (width, height)
        for shelf in sheet['shelves']:   # a row: [y, row height, x cursor]
            if h <= shelf[1] and shelf[2] + w + GAP <= sheet_width:
                return _put(sheet, part, shelf[2], shelf[0], turned, w, h, shelf)
        top = (sheet['shelves'][-1][0] + sheet['shelves'][-1][1] + GAP) if sheet['shelves'] else GAP
        if top + h + GAP <= sheet_height and GAP + w + GAP <= sheet_width:
            shelf = [top, h, GAP]
            sheet['shelves'].append(shelf)
            return _put(sheet, part, shelf[2], top, turned, w, h, shelf)
    return False


def _put(sheet, part, x, y, turned, w, h, shelf):
    sheet['parts'].append({'label': part['label'], 'x': x, 'y': y, 'turned': turned, 'angle': 90.0 if turned else 0.0, 'part': part, 'w': w, 'h': h,
                           'low': (0.0, 0.0) if not turned else (-part['height'], 0.0)})
    sheet['used'] += part['area']
    shelf[2] = x + w + GAP
    return True


def nest(meshes, mode='free'):
    """[{'stock': (thickness mm, material, (width, height)), 'parts': [{'label', 'x', 'y', 'angle', 'part', 'w', 'h'}], 'used': mm2}], one entry per stock sheet."""
    if mode not in ('free', 'rect'):
        raise ValueError('nest mode must be free or rect')
    parts = parts_to_nest(meshes)
    return nest_free(parts) if mode == 'free' and all(p['loops'] for p in parts) else nest_rect(parts)


def nest_csv(meshes, mode='free'):
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['sheet', 'stock', 'part', 'x_mm', 'y_mm', 'angle_deg', 'width_mm', 'height_mm', 'sheet_used_percent'])
    for number, sheet in enumerate(nest(meshes, mode), 1):
        thickness, material, size = sheet['stock']
        stock = f'{size[0]:g} x {size[1]:g} x {thickness:g} {material}'.strip()
        percent = 100 * sheet['used'] / (size[0] * size[1])
        for item in sheet['parts']:
            writer.writerow([number, stock, item['label'], f"{item['x']:.1f}", f"{item['y']:.1f}", f"{item['angle']:g}", f"{item['w']:.1f}", f"{item['h']:.1f}", f'{percent:.1f}'])
    return out.getvalue().encode('utf-8')


def _transform(item, part, placement):
    """A drawn item in sheet coordinates (millimetres, y up from the sheet's bottom left): turned about the part's corner and set at its place."""
    x0, y0 = part['origin']
    angle = placement['angle']
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    low = placement['low']

    def move(p):
        x, y = p[0] - x0, p[1] - y0
        return (placement['x'] + x * c - y * s - low[0], placement['y'] + x * s + y * c - low[1])
    kind = item[0]
    if kind in ('line', 'bend'):
        return (kind, move(item[1]), move(item[2]), *item[3:])
    if kind == 'circle':
        return (kind, move(item[1]), item[2])
    return (kind, move(item[1]), item[2], item[3] + angle, item[4] + angle)


def nest_svg(meshes, mode='free'):
    from xml.sax.saxutils import escape
    from mtstudio.kernel.geometry_drawing import _arc_path
    sheets = nest(meshes, mode)
    scale = 0.3
    gap = 40.0
    width = max(s['stock'][2][0] for s in sheets) * scale + 2 * gap
    height = sum(s['stock'][2][1] * scale + gap + 30 for s in sheets) + gap
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" height="{height:.0f}" font-family="Arial, sans-serif" font-size="12">',
           '<rect width="100%" height="100%" fill="#ffffff"/>']
    top = gap
    for number, sheet in enumerate(sheets, 1):
        thickness, material, (sheet_width, sheet_height) = sheet['stock']
        percent = 100 * sheet['used'] / (sheet_width * sheet_height)
        out.append(f'<text x="{gap}" y="{top + 14:.0f}" font-weight="bold">SHEET {number} · {sheet_width:g} x {sheet_height:g} x {thickness:g} mm {escape(material)} · {percent:.1f}% of the sheet is parts · {len(sheet["parts"])} parts</text>')
        base_y = top + 30 + sheet_height * scale
        out.append(f'<g class="sheet" data-sheet="{number}"><rect x="{gap}" y="{top + 30:.1f}" width="{sheet_width * scale:.1f}" height="{sheet_height * scale:.1f}" fill="#f5f5f0" stroke="#111" stroke-width="1"/>')
        place = lambda p, base_y=base_y: (gap + p[0] * scale, base_y - p[1] * scale)
        for placement in sheet['parts']:
            part = placement['part']
            out.append(f'<g class="nested" data-part="{escape(placement["label"])}" data-angle="{placement["angle"]:g}">')
            for item in part['drawn']:
                moved = _transform(item, part, placement)
                if moved[0] == 'line':
                    (x0, y0), (x1, y1) = place(moved[1]), place(moved[2])
                    out.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#111" stroke-width="0.8"/>')
                elif moved[0] == 'bend':
                    (x0, y0), (x1, y1) = place(moved[1]), place(moved[2])
                    out.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="#1a7f37" stroke-width="0.5" stroke-dasharray="6 2 2 2"/>')
                elif moved[0] == 'circle':
                    cx, cy = place(moved[1])
                    out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{moved[2] * scale:.2f}" fill="none" stroke="#111" stroke-width="0.8"/>')
                else:
                    out.append(f'<path d="{_arc_path(moved[1], moved[2], moved[3], moved[4], place)}" fill="none" stroke="#111" stroke-width="0.8"/>')
            label_x, label_y = place((placement['x'] + 2, placement['y'] + placement['h'] / 2))
            out.append(f'<text x="{label_x:.1f}" y="{label_y:.1f}" fill="#0b5cad" font-size="10">{escape(placement["label"])}</text></g>')
        out.append('</g>')
        top += sheet_height * scale + gap + 30
    out.append('</svg>')
    return '\n'.join(out).encode('utf-8')
