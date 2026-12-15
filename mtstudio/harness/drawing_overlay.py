"""The part a spec gives, laid over the drawing it was read from: are its edges where the drawing has lines?

Every other check compares the spec with itself or with the built part, so a size read wrong passes them all (Practice Problem 1.17,
2026-12-12: an arm 24 tall read as 36, and a green card). A drawing's views are drawn to scale, so the page itself can answer, with no
model: each view of the part is projected with its hidden lines removed, found on the page by its line directions at any scale and place,
and an edge with no line under it is a size or a shape that was misread.

It speaks only when it found the view: a photo, a hand sketch, or a view that is not on the page gives no finding.
"""
from __future__ import annotations

import base64
import io
import math

BINS = 6            # line directions told apart (30 degrees each)
LONG_SIDE = 1100    # px: the page is brought to this before it is searched
SMALLEST, LARGEST = 0.10, 0.95   # a view's larger side, as a fraction of the page's
STEP = 1.012        # from one scale to the next
KEPT = 8            # scales kept from the first, coarse search
ALONE = 0.1         # how much better the views must fit out of line with each other to be taken so (a sheet lines its views up)
NEAR = 2            # px: how far a line may be from the edge
RULED = 5           # a page with fewer long ruled lines is no drawing to scale
LONG_RUN = 70       # px: how long a ruled line is
RUN = 9             # px: the shortest run of line pixels that counts as a line


def _page(image: str):
    """The page's line pixels, one map for each direction: (maps, scale from the sent picture)."""
    import numpy as np
    from PIL import Image
    page = Image.open(io.BytesIO(base64.b64decode(image))).convert('L')
    factor = LONG_SIDE / max(page.size)
    page = page.resize((max(1, round(page.width * factor)), max(1, round(page.height * factor))), Image.LANCZOS)
    grey = np.asarray(page, dtype=np.float32)
    dy, dx = np.gradient(grey)
    strength = np.hypot(dx, dy)
    along = (np.arctan2(dy, dx) + math.pi / 2) % math.pi   # the line runs across its gradient
    strong = strength > 12
    maps = []
    for number in range(BINS):
        centre = number * math.pi / BINS
        off = np.abs((along - centre + math.pi / 2) % math.pi - math.pi / 2)
        maps.append(_runs(strong & (off <= 0.75 * math.pi / BINS), centre))
    return np.stack(maps), factor


def ruled(image: str) -> int:
    """How many long lines of the page run exactly along a row or a column. A drawing from a CAD system has dozens; a sketch by hand or a
    photo has next to none, and it is not to scale, so nothing is laid over it."""
    import numpy as np
    from PIL import Image
    page = Image.open(io.BytesIO(base64.b64decode(image))).convert('L')
    factor = LONG_SIDE / max(page.size)
    grey = np.asarray(page.resize((max(1, round(page.width * factor)), max(1, round(page.height * factor))), Image.LANCZOS), dtype=np.float32)
    count = 0
    for table in (grey, grey.T):
        strong = np.abs(np.diff(table, axis=0)) > 40
        edge = np.cumsum(np.pad(strong, ((0, 0), (1, 0))), axis=1)
        rows = ((edge[:, LONG_RUN:] - edge[:, :-LONG_RUN]) >= 0.97 * LONG_RUN).any(axis=1)
        count += int((rows & ~np.concatenate([[False], rows[:-1]])).sum())   # the two sides of one stroke often touch
    return count


def _runs(mask, along: float):
    """The pixels that lie in a run of RUN along the direction: letters and speckle have none, a part's edges do."""
    import numpy as np
    wide = _widen(mask, 1)   # a slanted line steps from row to row
    steps = [(round(math.sin(along) * n), round(math.cos(along) * n)) for n in range(RUN)]
    full = np.ones_like(mask)
    for dy, dx in steps:
        full &= np.roll(wide, (-dy, -dx), axis=(0, 1))
    out = np.zeros_like(mask)
    for dy, dx in steps:
        out |= np.roll(full, (dy, dx), axis=(0, 1))
    return out & mask


def _widen(mask, by: int):
    import numpy as np
    out = mask.copy()
    for axis in (-2, -1):
        grown = out.copy()
        for step in range(1, by + 1):
            for way in (step, -step):
                grown |= np.roll(out, way, axis=axis)
        out = grown
    return out


# the sides a view's two axes can be drawn from: (towards the viewer, the view's x on the page); y on the page is up
SIDES = {'XZ': {'front': ((0, -1, 0), (1, 0, 0)), 'back': ((0, 1, 0), (-1, 0, 0))},
         'XY': {'top': ((0, 0, 1), (1, 0, 0)), 'bottom': ((0, 0, -1), (1, 0, 0))},
         'YZ': {'right': ((1, 0, 0), (0, 1, 0)), 'left': ((-1, 0, 0), (0, -1, 0))}}


def edges_of(shape, side: tuple) -> list:
    """The visible edges from one side, as polylines in mm with y down (as on a page). Smooth edges (where a round runs out) are left
    out: many drawings do not show them."""
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_drawing import _polylines
    algo = HLRBRep_Algo()
    algo.Add(shape)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*side[0]), gp_Dir(*side[1]))))
    algo.Update()
    algo.Hide()
    hlr = HLRBRep_HLRToShape(algo)
    return [[(x, -y) for x, y in line] for compound in (hlr.VCompound(), hlr.OutLineVCompound()) for line in _polylines(compound, 0.05)]


def _samples(lines: list, scale: float):
    """Points about a pixel apart along the edges at one scale: (x, y, direction bin, which edge)."""
    import numpy as np
    out = []
    for index, line in enumerate(lines):
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            length = math.hypot(x1 - x0, y1 - y0) * scale
            if length < 1e-6:
                continue
            count = max(1, round(length))
            t = (np.arange(count) + 0.5) / count
            turn = round((math.atan2(y1 - y0, x1 - x0) % math.pi) / (math.pi / BINS)) % BINS
            out.append(np.stack([(x0 + (x1 - x0) * t) * scale, (y0 + (y1 - y0) * t) * scale, np.full(count, turn), np.full(count, index)]))
    return np.concatenate(out, axis=1) if out else np.zeros((4, 0))


def _shares(lines: list, spectra, shape: tuple, scale: float):
    """The share of the edges that lies on lines with the part's own zero at each place on the page (and up to a page outside it, as the
    zero may be off the part): an array of three pages each way. None when the view is larger than the page."""
    import numpy as np
    height, width = shape
    points = _samples(lines, scale)
    if not points.shape[1]:
        return None
    low_x, low_y = math.floor(points[0].min()), math.floor(points[1].min())
    wide, high = int(points[0].max() - low_x) + 2, int(points[1].max() - low_y) + 2
    if wide >= width or high >= height:
        return None
    total = np.zeros((height, width // 2 + 1), dtype=np.complex64)
    for turn in range(BINS):
        mine = points[2] == turn
        if mine.any():
            stamp = np.zeros((height, width), dtype=np.float32)
            np.add.at(stamp, ((points[1][mine] - low_y).astype(int), (points[0][mine] - low_x).astype(int)), 1.0)
            total += spectra[turn] * np.conj(np.fft.rfft2(stamp))
    found = np.fft.irfft2(total, s=(height, width))[:height - high, :width - wide] / points.shape[1]
    out = np.zeros((3 * height, 3 * width), dtype=np.float32)
    top, left = height - low_y, width - low_x   # the part's zero is (low_x, low_y) back from where its box starts
    if top < 0 or left < 0 or top + found.shape[0] > 3 * height or left + found.shape[1] > 3 * width:
        return None
    out[top:top + found.shape[0], left:left + found.shape[1]] = found
    return out


def _together(tables: dict, weight: dict, shape: tuple) -> tuple:
    """The views' best places at one scale: (their weighted share, {axes: (side, x, y)}). The front view lines up with the top view in x
    and with the side view in height, as a sheet lays them out, unless they fit far better out of line."""
    import numpy as np
    height, width = shape
    whole = sum(weight.values())
    best = {}
    for (axis, name), table in tables.items():
        if table is not None and (axis not in best or table.max() > best[axis][0]):
            best[axis] = (float(table.max()), name, *divmod(int(table.argmax()), table.shape[1])[::-1])
    alone = sum(weight[axis] * row[0] for axis, row in best.items()) / whole
    places = {axis: (row[1], row[2] - width, row[3] - height) for axis, row in best.items()}
    if 'XZ' not in best or len(best) < 2:
        return alone, places
    total, picks = weight['XZ'] * tables[('XZ', 'front')], {}
    for axis, along in (('XY', 0), ('YZ', 1)):   # the top view shares the front's columns, the side view its rows
        named = {name: table for (other, name), table in tables.items() if other == axis and table is not None}
        if not named:
            continue
        lanes = {name: table.max(axis=along) for name, table in named.items()}
        picks[axis] = (named, lanes, along)
        both = np.max(np.stack(list(lanes.values())), axis=0)
        total = total + weight[axis] * (both[None, :] if along == 0 else both[:, None])
    y, x = divmod(int(total.argmax()), total.shape[1])
    lined = float(total[y, x]) / whole
    if lined < alone - ALONE:
        return alone, places
    places = {'XZ': ('front', x - width, y - height)}
    for axis, (named, lanes, along) in picks.items():
        at = x if along == 0 else y
        name = max(lanes, key=lambda key: lanes[key][at])
        other = int(named[name][:, at].argmax() if along == 0 else named[name][at].argmax())
        places[axis] = (name, at - width, other - height) if along == 0 else (name, other - width, at - height)
    return max(lined, alone - ALONE), places


def _settle(lines: list, near, tight, scale: float, x: float, y: float) -> dict:
    """At full size, round the place found at half size: {score, scale, x, y, cover: the share of each edge that lies on a line}."""
    import numpy as np
    best = None
    for finer in [scale * (1 + step / 1000) for step in range(-10, 11, 2)]:
        points = _samples(lines, finer)
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                column, row = (points[0] + x + dx).round().astype(int), (points[1] + y + dy).round().astype(int)
                inside = (column >= 0) & (column < near.shape[2]) & (row >= 0) & (row < near.shape[1])
                hit = np.zeros(points.shape[1], dtype=bool)
                hit[inside] = near[points[2][inside].astype(int), row[inside], column[inside]]
                on = np.zeros(points.shape[1], dtype=bool)
                on[inside] = tight[points[2][inside].astype(int), row[inside], column[inside]]
                share = float(hit.mean())
                if best is None or share + 0.1 * on.mean() > best['rank']:   # among places as good, the one in the middle of the lines
                    best = {'score': share, 'rank': share + 0.1 * float(on.mean()), 'scale': finer, 'x': x + dx, 'y': y + dy,
                            'cover': [float(hit[points[3] == index].mean()) if (points[3] == index).any() else 1.0 for index in range(len(lines))]}
    return best


def fit(shape, axes: list, maps) -> dict:
    """Every view named by its axes, found on one page at one common scale (px per mm): {'scale', 'views': {axes: {side, lines, score,
    cover, x, y}}}. A view is tried from both sides."""
    import numpy as np
    sides = {axis: {name: edges_of(shape, side) for name, side in SIDES[axis].items() if name != 'back'} for axis in axes}
    sizes = {axis: max(max(p[k] for line in lines for p in line) - min(p[k] for line in lines for p in line) for k in (0, 1))
             for axis, named in sides.items() for lines in [next(iter(named.values()))] if lines}
    if not sizes:
        return {'scale': None, 'views': {}, 'whole': 0.0}
    weight = {axis: sum(math.dist(a, b) for line in next(iter(sides[axis].values())) for a, b in zip(line, line[1:])) for axis in sizes}

    def search(shrink: int, scales: list) -> list:
        """Every view at each scale on the page shrunk by `shrink`: [(the views' weighted share, their places)] for each scale."""
        small = maps[:, :maps.shape[1] // shrink * shrink, :maps.shape[2] // shrink * shrink]
        small = _widen(small.reshape(BINS, small.shape[1] // shrink, shrink, small.shape[2] // shrink, shrink).any(axis=(2, 4)), 1)
        spectra = [np.fft.rfft2(layer.astype(np.float32)) for layer in small]
        return [_together({(axis, name): _shares(lines, spectra, small.shape[1:], scale / shrink) for axis in sizes for name, lines in sides[axis].items()},
                          weight, small.shape[1:]) for scale in scales]
    first = SMALLEST * max(maps.shape[1:]) / max(sizes.values())
    coarse = [first * STEP ** (2 * n) for n in range(int(math.log(LARGEST / SMALLEST) / math.log(STEP) / 2) + 1)]
    total = [row[0] for row in search(4, coarse)]   # every scale on a small page, then the best few at twice the size
    peaks = []   # apart from each other: on the small page a whole band of small scales scores about the same
    for n in np.argsort(total)[::-1]:
        if len(peaks) < KEPT and all(abs(n - other) > 2 for other in peaks):
            peaks.append(int(n))
    kept = sorted({2 * n + step for n in peaks for step in range(-2, 3) if 2 * n + step >= 0})
    scales = [first * STEP ** n for n in kept]
    near, best, taken = _widen(maps, NEAR), None, []
    for (score, places), scale in sorted(zip(search(2, scales), scales), key=lambda row: -row[0][0]):
        if len(taken) == TRIED or any(abs(math.log(scale / other)) < 3 * math.log(STEP) for other in taken):
            continue
        taken.append(scale)
        views = {axis: {'side': name, 'lines': sides[axis][name], **_settle(sides[axis][name], near, maps, scale, 2 * x, 2 * y)} for axis, (name, x, y) in places.items()}
        whole = _whole(views)
        if best is None or whole > best[0]:
            best = (whole, {'scale': scale, 'views': views, 'whole': whole})
    return best[1]


def _whole(views: dict) -> float:
    """The share of the part's edge length in edges that lie on a line from end to end. Text covers half of every edge and none of them
    whole; where the part belongs, its right edges are covered whole however many are wrong."""
    rows = [(sum(math.dist(p, q) for p, q in zip(line, line[1:])), cover) for view in views.values() for line, cover in zip(view['lines'], view['cover'])]
    return sum(long for long, cover in rows if cover >= 0.9) / (sum(long for long, _ in rows) or 1)


NOT_ON_THE_PAGE = 'Laid over the drawing at its scale, the part does not fit its lines'   # how the finding starts (the Chat's re-read looks for it)
SURE = 0.5      # below this share, no view of the part was found on the page: a photo, a hand sketch, or a wholly different part
PLACED = 0.7    # with less of the part's edges on lines from end to end its place is a guess: no edges are named, no picture is shown
TRIED = 6       # places looked at closely
LOOSE = 0.85    # an edge with less than this share of it on a line has no line of its own
SHORT = 0.04    # edges shorter than this share of the part are not named (a small arc lies near some line anywhere)
NAMED = 4       # edges named for each view
WAYS = {'front': (1, 1), 'back': (-1, 1), 'top': (1, 1), 'bottom': (1, -1), 'right': (1, 1), 'left': (-1, 1)}   # page axes to the part's


def _named(line: list, side: str) -> tuple[float, str]:
    """An edge in the part's own mm: (its length, words)."""
    a, b = WAYS[side]
    points = [(a * x, -b * y) for x, y in line]
    long = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
    if math.dist(points[0], points[-1]) < 1e-3 and len(points) > 4:
        ring = points[:-1]
        middle = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
        across = [2 * math.dist(p, middle) for p in ring]
        if max(across) < 1.02 * min(across):
            return long, f'the circle of {max(across):.4g} mm at ({round(middle[0], 2):g}, {round(middle[1], 2):g})'
        return long, f'the closed curve round ({round(middle[0], 2):g}, {round(middle[1], 2):g})'
    kind = 'the edge' if long < 1.001 * math.dist(points[0], points[-1]) + 1e-6 else 'the arc'
    return long, f'{kind} from ({points[0][0]:.4g}, {points[0][1]:.4g}) to ({points[-1][0]:.4g}, {points[-1][1]:.4g})'


def _merged(shape):
    """The part with faces that lie in one plane (or one cylinder) made one: the seam between two features is no edge of the part, and a
    drawing shows no line there."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    try:
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
        unify.Build()
        return unify.Shape()
    except Exception:   # noqa: BLE001  (the kernel cannot merge them: the part as it is)
        return shape


def _in_mm(shape, unit: float):
    if unit == 1.0:
        return shape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    grow = gp_Trsf()
    grow.SetScale(gp_Pnt(0, 0, 0), unit)
    return BRepBuilderAPI_Transform(shape, grow, True).Shape()


def compare(shape, views: list, pages: list, unit: float = 1.0) -> dict | None:
    """The part against the drawing's pages. `views` are a spec's whole views ({name, axes}); `unit` is mm per unit of the shape (1000 for
    the Studio's metres). None when nothing can be said: no view, or the part was not found on any page. Else {'fits', 'score', 'views':
    [{axes, name, side, score, loose: [words]}], 'issue': one line for the reader ('' when it fits), 'page', 'found'}."""
    shape = _merged(_in_mm(shape, unit))
    axes = list(dict.fromkeys(row['axes'] for row in views or [] if row.get('axes') in SIDES))
    best = None
    for number, image in enumerate(pages or []):
        if ruled(image) < RULED:
            continue
        maps, factor = _page(image)
        found = fit(shape, axes, maps)
        if not found['views']:
            continue
        lengths = {axis: sum(math.dist(p, q) for line in row['lines'] for p, q in zip(line, line[1:])) for axis, row in found['views'].items()}
        score = sum(lengths[axis] * row['score'] for axis, row in found['views'].items()) / (sum(lengths.values()) or 1)
        if best is None or score > best['score']:
            best = {'score': score, 'page': number, 'factor': factor, 'found': found}
    if best is None or best['score'] < SURE:
        return None
    rows = []
    for axis, row in best['found']['views'].items():
        size = max(math.dist(p, q) for line in row['lines'] for p in line[:1] for other in row['lines'] for q in other[:1])
        loose = sorted((_named(line, row['side']) for line, cover in zip(row['lines'], row['cover']) if cover < LOOSE), reverse=True)
        name = next((str(view.get('name') or '') for view in views if view.get('axes') == axis), '') or row['side']
        rows.append({'axes': axis, 'name': name, 'side': row['side'], 'score': round(row['score'], 3),
                     'loose': list(dict.fromkeys(words for long, words in loose if long >= SHORT * size))[:NAMED]})
    off = [row for row in rows if row['loose']]   # one edge is enough: a hole 10 mm off left its view at 0.98 (Problem 1.14)
    issue = ''
    if off and best['found']['whole'] < PLACED:
        issue = (f"{NOT_ON_THE_PAGE}: the {' and '.join(row['name'] for row in off)} view{'s do' if len(off) > 1 else ' does'} not match at any scale. "
                 'A main size or the shape was misread: read again which two edges each dimension runs between.')
    elif off:
        issue = (NOT_ON_THE_PAGE + '. '
                 + ' '.join(f"{row['name'].capitalize()} view ({row['axes'][0].lower()}, {row['axes'][1].lower()} in mm): there is no line under {', '.join(row['loose'])}." for row in off)
                 + ' A dimension was given to the wrong edges, or misread.')
    return {'fits': not off, 'score': round(best['score'], 3), 'views': rows, 'issue': issue, 'page': best['page'], 'placed': best['found']['whole'] >= PLACED, 'found': best['found'], 'factor': best['factor']}


def _circles(result: dict) -> list:
    """The circles of a part laid over a page: (middle x, middle y, diameter) in searched px, the share on a line, and words for it."""
    rows = []
    for row in result['found']['views'].values():
        for line, cover in zip(row['lines'], row['cover']):
            words = _named(line, row['side'])[1]
            if words.startswith('the circle'):
                x, y = (sum(p[k] for p in line[:-1]) / (len(line) - 1) for k in (0, 1))
                rows.append((x * row['scale'] + row['x'], y * row['scale'] + row['y'], 2 * math.dist(line[0], (x, y)) * row['scale'], cover, words))
    return rows


def circles_missing(reading: dict, part: dict) -> list[str]:
    """The circles of a reading that lie on a circle of the drawing where the part has none, in words. The overlay asks only whether the
    part's edges are drawn, so a part without its hole fits every line (Problem 1.1, 2026-12-13): the reading can still show it is there."""
    if reading['page'] != part['page']:
        return []
    mine = _circles(part)
    return [words for x, y, across, cover, words in _circles(reading) if cover >= 0.9
            and not any(math.dist((x, y), row[:2]) <= 3 * NEAR and abs(across - row[2]) <= 3 * NEAR for row in mine)]


def picture(result: dict, pages: list) -> str | None:
    """The drawing with the part laid over it (PNG, base64): green where an edge has a line under it, red where it has none."""
    from PIL import Image, ImageDraw
    if result['found']['whole'] < PLACED:
        return None
    page = Image.open(io.BytesIO(base64.b64decode(pages[result['page']]))).convert('RGB')
    grow = max(1.0, 1500 / max(page.size))
    if grow > 1:
        page = page.resize((round(page.width * grow), round(page.height * grow)), Image.LANCZOS)
    full = grow / result['factor']   # searched px to picture px
    pen, box = ImageDraw.Draw(page), []
    for row in result['found']['views'].values():
        for line, cover in sorted(zip(row['lines'], row['cover']), key=lambda pair: -pair[1]):   # red last, on top
            points = [((x * row['scale'] + row['x']) * full, (y * row['scale'] + row['y']) * full) for x, y in line]
            box += points
            pen.line(points, fill=(0, 150, 60) if cover >= LOOSE else (230, 0, 0), width=3 if cover >= LOOSE else 5)
    if not box:
        return None
    pad = 0.08 * max(page.size)
    page = page.crop((max(0, int(min(x for x, _ in box) - pad)), max(0, int(min(y for _, y in box) - pad)),
                      min(page.width, int(max(x for x, _ in box) + pad)), min(page.height, int(max(y for _, y in box) + pad))))
    buffer = io.BytesIO()
    page.save(buffer, format='PNG', optimize=True)
    return base64.b64encode(buffer.getvalue()).decode()
