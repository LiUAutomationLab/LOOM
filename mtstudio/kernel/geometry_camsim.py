"""Milling G-code checked before it reaches a machine (Production audit PRD-018): cycle time, a stock simulation and a setup sheet.

    cycle_time(text)        the program's time: feed moves at their F, rapid moves at the shop's rapid speed, plus tool changes
    simulate(text, ...)     a height map of the stock (dexels seen from above) cut by the flat end mill along every move, compared with the parts'
                            own top surfaces: gouges (cut into the part), material left on the part (inner corners the tool cannot reach, an
                            unfinished pocket) and rapid moves through the stock (a crash)
    camsim_svg(...)         the simulated stock as a picture with the figures; camsetup_csv(...) the setup sheet: stock, work zero, fixture,
                            clamps, tool, spindle, feeds and the cycle time

The simulation is 2.5D: the stock is a height per grid cell, so undercuts are not seen. That is all a 2.5D program can cut.
"""
from __future__ import annotations

import base64
import csv
import io
import math
import re
import struct
import zlib

import numpy as np

RAPID_MM_MIN = 5000.0
TOOL_CHANGE_S = 8.0
WORD = re.compile(r'([GXYZIJFTMS])\s*(-?[0-9.]+)')


def moves(text):
    """[(kind, start xyz, end xyz, feed, centre xy or None, ccw)] of a G-code program, in millimetres. kind: 'rapid', 'feed', 'arc'."""
    found, at, mode, feed = [], (0.0, 0.0, 5.0), 0, 0.0
    tool_changes = 0
    for raw in text.splitlines():
        line = re.sub(r'\(.*?\)|;.*$', '', raw).upper()
        words = WORD.findall(line)
        if not words:
            continue
        values = {}
        for letter, number in words:
            if letter == 'G' and float(number) in (0, 1, 2, 3):
                mode = int(float(number))
            elif letter == 'M' and float(number) == 6:
                tool_changes += 1
            else:
                values.setdefault(letter, float(number))
        if 'F' in values:
            feed = values['F']
        if not any(k in values for k in 'XYZ'):
            continue
        end = (values.get('X', at[0]), values.get('Y', at[1]), values.get('Z', at[2]))
        if mode == 0:
            found.append(('rapid', at, end, RAPID_MM_MIN, None, False))
        elif mode == 1:
            found.append(('feed', at, end, feed, None, False))
        else:
            centre = (at[0] + values.get('I', 0.0), at[1] + values.get('J', 0.0))
            found.append(('arc', at, end, feed, centre, mode == 3))
        at = end
    return found, tool_changes


def _arc_points(start, end, centre, ccw, step=0.5):
    r = math.dist(start[:2], centre)
    a0 = math.atan2(start[1] - centre[1], start[0] - centre[0])
    a1 = math.atan2(end[1] - centre[1], end[0] - centre[0])
    sweep = (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
    if abs(sweep) < 1e-9:
        sweep = 2 * math.pi if ccw else -2 * math.pi       # a full circle
    count = max(2, int(abs(sweep) * max(r, 1e-6) / step) + 1)
    return [(centre[0] + r * math.cos(a0 + sweep * k / count), centre[1] + r * math.sin(a0 + sweep * k / count),
             start[2] + (end[2] - start[2]) * k / count) for k in range(count + 1)]


def _length(move):
    kind, start, end, _, centre, ccw = move
    if kind != 'arc':
        return math.dist(start, end)
    points = _arc_points(start, end, centre, ccw)
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def cycle_time(text, rapid=RAPID_MM_MIN, tool_change=TOOL_CHANGE_S):
    """{'total_s', 'cutting_s', 'rapid_s', 'cutting_mm', 'rapid_mm', 'tool_changes'}: feed moves at their F (mm/min), rapid moves at `rapid`. Machines
    accelerate, so the real time is somewhat longer; most CAM systems give this same figure."""
    found, changes = moves(text)
    cutting = rapid_mm = cutting_s = rapid_s = 0.0
    for move in found:
        length = _length(move)
        if move[0] == 'rapid':
            rapid_mm += length
            rapid_s += length / rapid * 60
        else:
            cutting += length
            cutting_s += length / max(move[3], 1e-6) * 60
    return {'total_s': cutting_s + rapid_s + changes * tool_change, 'cutting_s': cutting_s, 'rapid_s': rapid_s, 'cutting_mm': cutting, 'rapid_mm': rapid_mm,
            'tool_changes': changes}


# ---------------------------------------------------------------- the parts seen from above
def part_heights(layout, cell, origin, shape):
    """A height map (mm, Z 0 at each part's top) of the parts' top surfaces as laid out by cam_gcode, NaN where no part is: the target the stock
    should end at. layout: [{'shape', 'shift', 'x0', 'y0', 'z1'}] (mm)."""
    from mtstudio.kernel.geometry_make_exports import _triangles
    target = np.full(shape, np.nan)
    ox, oy = origin
    for item in layout:
        for _, points, triangles in _triangles(item['shape']):
            p = np.array(points, dtype=float)
            if not len(p):
                continue
            p[:, 0] = p[:, 0] - item['x0'] + item['shift']
            p[:, 1] = p[:, 1] - item['y0']
            p[:, 2] = p[:, 2] - item['z1']
            for i, j, k in triangles:
                a, b, c = p[i], p[j], p[k]
                det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(det) < 1e-12:
                    continue                                   # a wall seen edge-on from above
                lo_x, hi_x = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
                lo_y, hi_y = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
                c0, c1 = max(0, int((lo_x - ox) / cell)), min(shape[1] - 1, int((hi_x - ox) / cell) + 1)
                r0, r1 = max(0, int((lo_y - oy) / cell)), min(shape[0] - 1, int((hi_y - oy) / cell) + 1)
                if c1 < c0 or r1 < r0:
                    continue
                xs = ox + (np.arange(c0, c1 + 1) + 0.5) * cell
                ys = oy + (np.arange(r0, r1 + 1) + 0.5) * cell
                gx, gy = np.meshgrid(xs, ys)
                w1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / det
                w2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / det
                w3 = 1 - w1 - w2
                inside = (w1 >= -1e-9) & (w2 >= -1e-9) & (w3 >= -1e-9)
                if not inside.any():
                    continue
                z = w1 * a[2] + w2 * b[2] + w3 * c[2]
                block = target[r0:r1 + 1, c0:c1 + 1]
                block[inside] = np.fmax(block[inside], z[inside])
    return target


# ---------------------------------------------------------------- the stock cut
def simulate(text, tool_mm, layout, margin=None, cell=None, tolerance=0.05):
    """The stock after the program: a plate as thick as the thickest part, its top at Z 0, `margin` mm around the laid-out parts, cut by a flat end
    mill of `tool_mm` along every move below Z 0. Returns figures and the height maps."""
    r = tool_mm / 2
    margin = tool_mm + 10.0 if margin is None else margin
    width = max(item['shift'] + item['x1'] - item['x0'] for item in layout)
    depth = max(item['y1'] - item['y0'] for item in layout)
    thick = max(item['z1'] - item['z0'] for item in layout)
    if cell is None:
        cell = max(0.2, min(1.0, tool_mm / 8))
        while (width + 2 * margin) * (depth + 2 * margin) / cell ** 2 > 1.5e6:
            cell *= 1.25
    origin = (-margin, -margin)
    shape = (int(math.ceil((depth + 2 * margin) / cell)), int(math.ceil((width + 2 * margin) / cell)))
    stock = np.zeros(shape)
    found, _ = moves(text)
    span = int(math.ceil(r / cell)) + 1
    crashes = []
    removed_before = float(stock.sum())
    for move in found:
        kind, start, end = move[:3]
        lifting = kind == 'rapid' and end[2] >= start[2] and math.dist(start[:2], end[:2]) < 1e-6   # straight up out of its own cut: safe
        if kind == 'arc':
            points = _arc_points(start, end, move[4], move[5], step=cell / 2)
        else:
            count = max(1, int(math.dist(start, end) / (cell / 2)))
            points = [tuple(s + (e - s) * k / count for s, e in zip(start, end)) for k in range(count + 1)]
        for x, y, z in points:
            if z >= 0:
                continue
            col, row = int((x - origin[0]) / cell), int((y - origin[1]) / cell)
            r0, c0 = row - span, col - span
            rr0, cc0 = max(r0, 0), max(c0, 0)
            rr1, cc1 = min(row + span + 1, shape[0]), min(col + span + 1, shape[1])
            if rr1 <= rr0 or cc1 <= cc0:
                continue
            block = stock[rr0:rr1, cc0:cc1]
            dx = origin[0] + (np.arange(cc0, cc1) + 0.5) * cell - x      # the cells whose centres are under the tool, from its exact centre
            dy = origin[1] + (np.arange(rr0, rr1) + 0.5) * cell - y
            mask = dy[:, None] ** 2 + dx[None, :] ** 2 <= r * r + 1e-9
            if kind == 'rapid' and not lifting and (block[mask] > z + 0.01).any():
                crashes.append((x, y, z))
            np.minimum(block, np.where(mask, max(z, -thick), 0.0), out=block, where=mask)
    target = part_heights(layout, cell, origin, shape)
    on_part = ~np.isnan(target)
    from scipy.ndimage import binary_erosion
    inner = binary_erosion(on_part, iterations=1)       # a rim cell is half part, half the tool's slot: judged by the cells inside it
    gouge = inner & (stock < target - tolerance)
    left = on_part & (stock > target + tolerance)
    area = cell * cell
    return {'cell_mm': cell, 'origin': origin, 'stock': stock, 'target': target, 'gouge': gouge, 'left': left, 'thick': thick,
            'removed_cm3': (removed_before - float(stock.sum())) * area / 1000,
            'gouge_mm2': float(gouge.sum()) * area, 'gouge_depth_mm': float(np.nanmax(np.where(gouge, target - stock, 0))) if gouge.any() else 0.0,
            'left_cm3': float(np.nansum(np.where(left, stock - target, 0))) * area / 1000, 'left_mm2': float(left.sum()) * area,
            'crashes': crashes[:20], 'crash_count': len(crashes),
            'stock_mm': (width + 2 * margin, depth + 2 * margin, thick)}


# ---------------------------------------------------------------- pictures and the setup sheet
def _png(rgb):
    """A PNG of an (h, w, 3) uint8 array, rows top first."""
    height, width, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[row].tobytes() for row in range(height))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')


def picture(result):
    """The stock seen from above: light grey uncut, darker the deeper; red where the part is gouged, orange where material is left on it, blue
    outline of the parts."""
    stock, thick = result['stock'], max(result['thick'], 1e-6)
    shade = (235 - np.clip(-stock / thick, 0, 1) * 170).astype(np.uint8)
    rgb = np.stack([shade, shade, shade], axis=-1)
    on_part = ~np.isnan(result['target'])
    rgb[on_part & ~result['gouge'] & ~result['left']] = (np.array([150, 185, 225]) * 0.5 + rgb[on_part & ~result['gouge'] & ~result['left']] * 0.5).astype(np.uint8)
    rgb[result['left']] = (240, 160, 40)
    rgb[result['gouge']] = (210, 30, 30)
    return rgb[::-1]                                   # rows top first: Y up on screen


def camsim_svg(text, tool_mm, layout, rapid=RAPID_MM_MIN):
    result = simulate(text, tool_mm, layout)
    time = cycle_time(text, rapid)
    rgb = picture(result)
    height, width = rgb.shape[:2]
    scale = min(900 / width, 520 / height, 4.0)
    w, h = width * scale, height * scale
    summary = {'cycle_min': round(time['total_s'] / 60, 2), 'cutting_min': round(time['cutting_s'] / 60, 2), 'rapid_min': round(time['rapid_s'] / 60, 2),
               'removed_cm3': round(result['removed_cm3'], 2), 'gouge_mm2': round(result['gouge_mm2'], 1), 'gouge_depth_mm': round(result['gouge_depth_mm'], 3),
               'left_cm3': round(result['left_cm3'], 3), 'left_mm2': round(result['left_mm2'], 1), 'rapid_crashes': result['crash_count'], 'cell_mm': round(result['cell_mm'], 3),
               'stock_mm': [round(v, 1) for v in result['stock_mm']]}
    verdict = ('GOUGES THE PART' if result['gouge_mm2'] else 'RAPID MOVE THROUGH THE STOCK' if result['crash_count'] else 'no gouges, no rapid moves in the stock')
    lines = [f'Cycle time about {summary["cycle_min"]:.1f} min ({summary["cutting_min"]:.1f} cutting, {summary["rapid_min"]:.1f} rapid at {rapid:g} mm/min)',
             f'Removed {summary["removed_cm3"]:.1f} cm3 of a {summary["stock_mm"][0]:g} x {summary["stock_mm"][1]:g} x {summary["stock_mm"][2]:g} mm plate · {verdict}',
             f'Left on the part: {summary["left_cm3"]:.2f} cm3 over {summary["left_mm2"]:.0f} mm2 (inner corners under the tool radius, uncut pockets)'
             + (f' · gouged {summary["gouge_mm2"]:.0f} mm2, up to {summary["gouge_depth_mm"]:.2f} mm deep' if result['gouge_mm2'] else '')]
    png = base64.b64encode(_png(np.ascontiguousarray(rgb))).decode('ascii')
    import json
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {max(w, 640) + 20:.0f} {h + 100:.0f}" font-family="Arial, sans-serif" font-size="13" '
           f'data-summary=\'{json.dumps(summary)}\'>',
           '<rect width="100%" height="100%" fill="#fff"/>']
    alarm = ' fill="#b00020" font-weight="bold"'
    for k, line in enumerate(lines):
        style = alarm if k == 1 and (result['gouge_mm2'] or result['crash_count']) else ''
        out.append(f'<text x="10" y="{20 + 18 * k}"{style}>{line}</text>')
    out.append(f'<image x="10" y="70" width="{w:.0f}" height="{h:.0f}" style="image-rendering:pixelated" href="data:image/png;base64,{png}"/>')
    out.append(f'<text x="10" y="{h + 90:.0f}" fill="#555" font-size="11">Seen from above, {result["cell_mm"]:.2f} mm cells. Grey: the stock, darker where deeper; blue: the part; orange: left on the part; red: cut into the part.</text>')
    out.append('</svg>')
    return '\n'.join(out).encode('utf-8'), summary


def fixture_for(layout, tabs):
    """How to hold the plate: through cuts need a spoilboard under the plate; tabs keep the parts in it, else screws through each part's waste."""
    thick = max(item['z1'] - item['z0'] for item in layout)
    if thick > 40:
        return 'Vise with parallels: the plate is thick; grip at least 5 mm below the deepest cut and face the top first'
    if tabs:
        return f'Plate clamped or screwed to a spoilboard outside the parts; {int(tabs)} holding tabs per outline keep the parts in the plate'
    return 'Plate on a spoilboard, with vacuum or a screw through each part\'s waste: no holding tabs, so the parts come loose on the last pass'


def camsetup_csv(text, opts, layout, rpm, material, rapid=RAPID_MM_MIN):
    """The setup sheet as CSV (item, value): what the operator needs before pressing start."""
    time = cycle_time(text, rapid)
    margin = opts['tool'] + 10.0
    width = max(item['shift'] + item['x1'] - item['x0'] for item in layout) + 2 * margin
    depth = max(item['y1'] - item['y0'] for item in layout) + 2 * margin
    thick = max(item['z1'] - item['z0'] for item in layout)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['item', 'value'])
    rows = [('Program', f'{len([l for l in text.splitlines() if l.strip()])} lines, post {opts.get("post", "generic")}'),
            ('Stock', f'{width:.0f} x {depth:.0f} x {thick:.1f} mm{" " + material if material else ""} ({margin:g} mm round the parts)'),
            ('Work zero', f'X Y: the front left corner of the first part, {margin:g} mm in from the stock\'s front left corner; Z: the top of the stock'),
            ('Fixture', fixture_for(layout, opts.get('tabs'))),
            ('Clamps', f'at the four corners of the stock, inside the {margin:g} mm margin: X {-margin / 2:.0f} and {width - margin * 1.5:.0f}, Y {-margin / 2:.0f} and {depth - margin * 1.5:.0f}'),
            ('Under the plate', f'a spoilboard: the cut goes {opts.get("through", 0.3):g} mm below the bottom'),
            ('Tool 1', f'{opts["tool"]:g} mm flat end mill, stick-out over {thick + 5:.0f} mm'),
            ('Spindle', f'{rpm:g} rpm'),
            ('Feeds', f'{opts["feed"]:g} mm/min cutting, {opts["plunge"]:g} mm/min ramping; step down {opts["stepdown"]:g} mm, step over {opts["stepover"]:g} of the tool'),
            ('Cycle time', f'about {time["total_s"] / 60:.1f} min ({time["cutting_mm"] / 1000:.2f} m cutting, {time["rapid_mm"] / 1000:.2f} m rapid at {rapid:g} mm/min)')]
    for item in layout:
        rows.append((f'Part {item["label"]}', f'{item["x1"] - item["x0"]:.1f} x {item["y1"] - item["y0"]:.1f} x {item["z1"] - item["z0"]:.1f} mm at X {item["shift"]:.1f}'))
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')
