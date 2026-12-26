"""The drawing sheet engine (MT_DRAWINGS.md, build phase 1).

A sheet is composed once into a **display list** laid out in millimetres of paper, origin at the
bottom-left corner of the trimmed sheet, y up (as on an ISO drawing). The SVG and PDF writers in
`drawing_render` only translate that list, so screen and print can never differ.

What the sheet carries in this phase:
- ISO 5457 paper (A4, A3; A2-A0 accepted), the drawing frame (20 mm filing margin on the left, 10 mm
  elsewhere), centring marks and the grid reference system (zones of about 50 mm, numbers along the
  top and bottom, letters up the sides, no I or O);
- an ISO 7200 title block 180 mm wide in the bottom-right corner, filled from named fields, with the
  ISO 5456-2 projection symbol;
- the standard views of the subject, hidden-line removed by Open CASCADE, arranged by first-angle or
  third-angle projection (ISO 5456-2), plus an optional isometric view, at the largest ISO 5455
  standard scale that fits the free area;
- overall size dimensions per view, drawn to ISO 129-1 (the full dimensioning rules come in phase 3).

Line widths follow ISO 128-20 line groups (0.5 / 0.25 mm on A4 and A3, 0.7 / 0.35 mm on larger sheets);
the frame line is 0.7 mm. Text follows ISO 3098 sizes (1.8 mm labels, 3.5 mm values, 5 and 7 mm titles).
"""
import datetime
import math
import re
import threading
from fractions import Fraction

from mtstudio.kernel.drawing_standards import INCH_FIELDS, INCH_MARGIN, INCH_SIZES, beside, broken_line, papers as paper_series, title_block

# ---------------------------------------------------------------- paper (ISO 216 / ISO 5457)
SIZES = {'A0': (1189.0, 841.0), 'A1': (841.0, 594.0), 'A2': (594.0, 420.0), 'A3': (420.0, 297.0), 'A4': (297.0, 210.0), **INCH_SIZES}   # landscape; A to E are the inch papers (drawing_standards.py)
DEFAULT_ORIENTATION = {'A4': 'portrait'}            # everything else defaults to landscape
FIELDS_ALONG = {'A0': (24, 16), 'A1': (16, 12), 'A2': (12, 8), 'A3': (8, 6), 'A4': (6, 4), **INCH_FIELDS}   # zones along the long, short edge
MARGIN_LEFT, MARGIN = 20.0, 10.0
ZONE_LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'           # ISO 5457: no I and no O

# ---------------------------------------------------------------- scales (ISO 5455)
STANDARD_SCALES = [Fraction(50), Fraction(20), Fraction(10), Fraction(5), Fraction(2), Fraction(1),
                   Fraction(1, 2), Fraction(1, 5), Fraction(1, 10), Fraction(1, 20), Fraction(1, 50), Fraction(1, 100),
                   Fraction(1, 200), Fraction(1, 500), Fraction(1, 1000)]


def scale_label(scale):
    scale = Fraction(scale)
    return f'{scale.numerator}:{scale.denominator}'


def parse_scale(text):
    """'1:2' -> Fraction(1, 2); a number is taken as the ratio itself."""
    if isinstance(text, (int, float, Fraction)):
        return Fraction(text).limit_denominator(10000)
    left, _, right = str(text).partition(':')
    return Fraction(int(left), int(right)) if right else Fraction(left).limit_denominator(10000)


# ---------------------------------------------------------------- line conventions (ISO 128-20)
def line_group(size):
    return (0.7, 0.35) if size in ('A0', 'A1', 'A2', 'C', 'D', 'E') else (0.5, 0.25)


def dash_pattern(line_type, narrow):
    """Dash arrays in millimetres for the ISO 128-20 line types, proportional to the narrow width d."""
    d = narrow
    if line_type == 'dashed':          # type 02: dash 12d, gap 3d
        return [12 * d, 3 * d]
    if line_type == 'chain':           # type 04: long dash 24d, gap 3d, dot 0.5d, gap 3d
        return [24 * d, 3 * d, 0.5 * d, 3 * d]
    if line_type == 'phantom':         # type 05: long dash, two dots
        return [24 * d, 3 * d, 0.5 * d, 3 * d, 0.5 * d, 3 * d]
    return None


# ---------------------------------------------------------------- the display list
class DisplayList:
    """Items in paper millimetres. Every item names its `layer` (an ISO 13567-style object class) and
    the `role` of what it belongs to, so a canvas can map a click back to the source."""

    def __init__(self, upright=False):
        self.items = []
        self.upright = upright      # ASME: every size reads from the bottom of the sheet

    def add(self, kind, layer, role='', **fields):
        self.items.append({'kind': kind, 'layer': layer, 'role': role, **fields})

    def line(self, a, b, width, layer, role='', line_type='continuous', part=''):
        """`part` says what a dimension-layer line is ('ext' extension line, 'dim' dimension line, 'leader'), for the layout checker."""
        extra = {'part': part} if part else {}
        self.add('polyline', layer, role, points=[tuple(a), tuple(b)], width=width, line_type=line_type, **extra)

    def polyline(self, points, width, layer, role='', line_type='continuous', closed=False):
        self.add('polyline', layer, role, points=[tuple(p) for p in points], width=width, line_type=line_type, closed=closed)

    def rect(self, x0, y0, x1, y1, width, layer, role=''):
        self.polyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], width, layer, role, closed=True)

    def circle(self, centre, radius, width, layer, role='', line_type='continuous'):
        self.add('circle', layer, role, centre=tuple(centre), radius=radius, width=width, line_type=line_type)

    def polygon(self, points, layer, role=''):                       # filled, no outline (arrowheads, marks)
        self.add('polygon', layer, role, points=[tuple(p) for p in points])

    def text(self, position, text, size, layer, role='', anchor='start', bold=False, rotate=0.0):
        """`position` is the start, middle or end of the baseline (by `anchor`); `rotate` in degrees, counter-clockwise."""
        self.add('text', layer, role, position=tuple(position), text=str(text), size=size, anchor=anchor, bold=bold, rotate=rotate)


# ---------------------------------------------------------------- frame, centring marks, zones
def sheet_box(size, orientation=None):
    if size not in SIZES:
        raise ValueError(f'Unknown sheet size {size!r}; use one of {", ".join(SIZES)}')
    orientation = orientation or DEFAULT_ORIENTATION.get(size, 'landscape')
    if orientation not in ('landscape', 'portrait'):
        raise ValueError(f'Orientation must be landscape or portrait, not {orientation!r}')
    long, short = SIZES[size]
    return (long, short, orientation) if orientation == 'landscape' else (short, long, orientation)


def frame_rect(width, height, size=None):
    if size in INCH_SIZES:
        return INCH_MARGIN, INCH_MARGIN, width - INCH_MARGIN, height - INCH_MARGIN
    return MARGIN_LEFT, MARGIN, width - MARGIN, height - MARGIN


def zone_edges(lo, hi, count):
    """Zone boundaries along one frame edge: fields of 50 mm measured both ways from the centring mark,
    the end fields taking what is left (ISO 5457)."""
    centre, half = (lo + hi) / 2, count // 2
    inner = [centre + 50.0 * k for k in range(-half + 1, half)]
    return [lo, *[x for x in inner if lo < x < hi], hi]


def draw_frame(out, size, width, height):
    x0, y0, x1, y1 = frame_rect(width, height, size)
    inch = size in INCH_SIZES
    out.rect(x0, y0, x1, y1, 0.7, 'frame', 'frame')
    # centring marks: from the trimmed edge to 5 mm inside the frame, at the middle of each side
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for a, b in (((0, cy), (x0 + 5, cy)), ((width, cy), (x1 - 5, cy)), ((cx, 0), (cx, y0 + 5)), ((cx, height), (cx, y1 - 5))):
        out.line(a, b, 0.7, 'frame', 'centring-mark')
    along_long, along_short = FIELDS_ALONG[size]
    nx, ny = (along_long, along_short) if width >= height else (along_short, along_long)
    edges = (lambda lo, hi, count: [lo + (hi - lo) * k / count for k in range(count + 1)]) if inch else zone_edges
    xs, ys = edges(x0, x1, nx), edges(y0, y1, ny)
    narrow = 0.35
    for x in xs[1:-1]:                                  # ticks in the margins, top and bottom
        if abs(x - cx) > 1e-6:
            out.line((x, y1), (x, height - 5), narrow, 'frame', 'zone')
            out.line((x, y0), (x, 5), narrow, 'frame', 'zone')
    for y in ys[1:-1]:
        if abs(y - cy) > 1e-6:
            out.line((x0, y), (x0 - 5, y), narrow, 'frame', 'zone')
            out.line((x1, y), (width - 5, y), narrow, 'frame', 'zone')
    if nx * ny == 1:                                    # an A sheet has no zones
        return xs, ys
    # labels: numbers left to right, letters top to bottom (counted from the corner opposite the title block); on an inch sheet from the title block: right to left, bottom to top
    if inch:
        xs, ys = xs[::-1], ys[::-1]
    for index in range(len(xs) - 1):
        mid = (xs[index] + xs[index + 1]) / 2
        for y in ((y1 + height) / 2 - 1.75, y0 / 2 - 1.75):
            out.text((mid, y), index + 1, 3.5, 'frame', 'zone-label', anchor='middle')
    for index in range(len(ys) - 1):
        mid = (ys[-1 - index] + ys[-2 - index]) / 2 - 1.75
        letter = ZONE_LETTERS[index % len(ZONE_LETTERS)]
        out.text((x0 - 5, mid), letter, 3.5, 'frame', 'zone-label', anchor='middle')
        out.text(((x1 + width) / 2, mid), letter, 3.5, 'frame', 'zone-label', anchor='middle')
    return xs, ys


def zone_of(point, xs, ys):
    """The zone reference ('C4') of a point on the sheet."""
    column = next((i for i in range(len(xs) - 1) if min(xs[i:i + 2]) <= point[0] <= max(xs[i:i + 2])), None)
    ys = ys[::-1]
    row = next((i for i in range(len(ys) - 1) if min(ys[i:i + 2]) <= point[1] <= max(ys[i:i + 2])), None)
    return None if column is None or row is None else f'{ZONE_LETTERS[row]}{column + 1}'


# ---------------------------------------------------------------- projection symbol (ISO 5456-2)
def projection_symbol(out, origin, projection, h=3.5, width=0.35):
    """A truncated cone: its front view (a trapezoid, narrow end on the left) and its view from the left
    (two concentric circles). First angle puts the circles on the right of the cone, third angle on the left.
    `origin` is the lower-left corner of a box about 6h wide and 2h high."""
    x, y = origin
    big, small, length, gap = 2 * h, h, 2 * h, 0.8 * h
    cy = y + h
    if projection == 'first':
        cone_x, circle_cx = x, x + length + gap + h
    else:
        circle_cx, cone_x = x + h, x + 2 * h + gap
    out.polyline([(cone_x, cy - small / 2), (cone_x + length, cy - big / 2), (cone_x + length, cy + big / 2), (cone_x, cy + small / 2)],
                 width, 'titleblock', 'projection-symbol', closed=True)
    out.circle((circle_cx, cy), big / 2, width, 'titleblock', 'projection-symbol')
    out.circle((circle_cx, cy), small / 2, width, 'titleblock', 'projection-symbol')
    left, right = min(cone_x, circle_cx - h) - 1, max(cone_x + length, circle_cx + h) + 1
    out.line((left, cy), (right, cy), width / 2, 'titleblock', 'projection-symbol', 'chain')
    out.line((circle_cx, cy - h - 1), (circle_cx, cy + h + 1), width / 2, 'titleblock', 'projection-symbol', 'chain')
    return right - left + 2


# ---------------------------------------------------------------- title block (ISO 7200)
# A template is plain data so the phase-2 parser can produce the same shape from an MT document
# (`kind DrawingTemplate`). Rows are listed from the bottom of the block upwards; cell widths in each row
# add up to the block width. A cell shows a small label and the value of `field`.
TITLE_BLOCK_ISO7200 = {
    'name': 'TitleBlock.ISO7200',
    'width': 180.0,
    'rows': [
        {'height': 10.0, 'cells': [
            {'label': 'Identification number', 'field': 'drawing.id', 'width': 80, 'size': 5.0, 'bold': True},
            {'label': 'Rev.', 'field': 'drawing.revision', 'width': 15, 'size': 3.5},
            {'label': 'Date of issue', 'field': 'drawing.date', 'width': 35, 'size': 3.5},
            {'label': 'Lang.', 'field': 'drawing.language', 'width': 15, 'size': 3.5},
            {'label': 'Sheet', 'field': 'sheet.number', 'width': 35, 'size': 3.5}]},
        {'height': 14.0, 'cells': [
            {'label': 'Title, supplementary title', 'field': 'drawing.title', 'second': 'drawing.subtitle', 'width': 110, 'size': 5.0, 'bold': True},
            {'label': 'Legal owner', 'field': 'drawing.owner', 'width': 70, 'size': 3.5}]},
        {'height': 9.0, 'cells': [
            {'label': 'Created by', 'field': 'drawing.drawnBy', 'width': 35, 'size': 3.5},
            {'label': 'Approved by', 'field': 'drawing.approvedBy', 'width': 35, 'size': 3.5},
            {'label': 'Document type', 'field': 'drawing.documentType', 'width': 40, 'size': 3.5},
            {'label': 'Document status', 'field': 'drawing.status', 'width': 35, 'size': 3.5},
            {'label': 'Technical reference', 'field': 'drawing.reference', 'width': 35, 'size': 3.5}]},
        {'height': 12.0, 'cells': [
            {'label': 'Scale', 'field': 'sheet.scale', 'width': 20, 'size': 3.5},
            {'label': 'Projection', 'symbol': 'projection', 'width': 30},
            {'label': 'Units', 'field': 'sheet.units', 'width': 15, 'size': 3.5},
            {'label': 'Material', 'field': 'part.material', 'width': 50, 'size': 3.5},
            {'label': 'Mass', 'field': 'part.mass', 'width': 25, 'size': 3.5},
            {'label': 'General tolerances', 'field': 'sheet.generalTolerance', 'width': 40, 'size': 3.5}]},
    ],
}


def text_width(text, size):
    """Width in mm of Helvetica/Arial text whose capitals are `size` mm tall (the PDF writer uses the same metrics)."""
    from mtstudio.kernel.drawing_render import CAP_HEIGHT, helvetica_width
    return helvetica_width(str(text)) * size / CAP_HEIGHT


def fit_text(text, size, room):
    """Shrink text that does not fit a cell, down to 2.5 mm, then cut it with an ellipsis."""
    text = str(text)
    while size > 2.5 and text_width(text, size) > room:
        size = max(2.5, size - 0.5)
    while text and text_width(text, size) > room:
        text = text[:-2] + '…' if len(text) > 2 else ''
    return text, size


def title_block_height(template):
    return sum(row['height'] for row in template['rows'])


def draw_title_block(out, template, corner, fields, projection):
    """`corner` is the bottom-right corner of the frame; the block sits inside it."""
    width, height = template['width'], title_block_height(template)
    x0, y0 = corner[0] - width, corner[1]
    out.rect(x0, y0, x0 + width, y0 + height, 0.7, 'titleblock', 'titleblock')
    y = y0
    for row in template['rows']:
        if y > y0:
            out.line((x0, y), (x0 + width, y), 0.35, 'titleblock', 'titleblock')
        x = x0
        for cell in row['cells']:
            if x > x0:
                out.line((x, y), (x, y + row['height']), 0.35, 'titleblock', 'titleblock')
            role = 'titleblock:' + (cell.get('field') or cell.get('symbol') or cell['label'])
            out.text((x + 1.2, y + row['height'] - 2.6), cell['label'], 1.8, 'titleblock', role)
            if cell.get('symbol') == 'projection':
                projection_symbol(out, (x + (cell['width'] - 6 * 2.5) / 2, y + 1.0), projection, h=2.5)
            else:
                value, size = fit_text(fields.get(cell['field'], ''), cell.get('size', 3.5), cell['width'] - 2.4)
                second = fields.get(cell.get('second', ''), '')
                if second:
                    out.text((x + 1.2, y + row['height'] - 3.6 - size), value, size, 'titleblock', role, bold=cell.get('bold', False))
                    small, ssize = fit_text(second, 2.5, cell['width'] - 2.4)
                    out.text((x + 1.2, y + 1.5), small, ssize, 'titleblock', role)
                else:
                    out.text((x + 1.2, y + 1.6), value, size, 'titleblock', role, bold=cell.get('bold', False))
            x += cell['width']
        y += row['height']
    return x0, y0, x0 + width, y0 + height


# ---------------------------------------------------------------- views
# direction toward the viewer and the view's x-axis; the view's y-axis is normal x x-axis
VIEW_DIRECTIONS = {
    'front': ((0, -1, 0), (1, 0, 0)),
    'top': ((0, 0, 1), (1, 0, 0)),
    'bottom': ((0, 0, -1), (1, 0, 0)),
    'left': ((-1, 0, 0), (0, -1, 0)),
    'right': ((1, 0, 0), (0, 1, 0)),
    'back': ((0, 1, 0), (-1, 0, 0)),
    'iso': ((1, -1, 1), (1, 1, 0)),
}
# where each principal view sits relative to the front view (column, row); row +1 is above (ISO 5456-2)
GRID = {
    'first': {'front': (0, 0), 'top': (0, -1), 'bottom': (0, 1), 'left': (1, 0), 'right': (-1, 0), 'back': (2, 0)},
    'third': {'front': (0, 0), 'top': (0, 1), 'bottom': (0, -1), 'right': (1, 0), 'left': (-1, 0), 'back': (2, 0)},
}
# the standard views of each projection when a drawing does not list its own
ARRANGEMENTS = {
    'first': {'front': (0, 0), 'top': (0, -1), 'left': (1, 0)},     # view from above below, view from the left on the right
    'third': {'front': (0, 0), 'top': (0, 1), 'right': (1, 0)},     # view from above above, view from the right on the right
}


def standard_views(projection, iso=True):
    """View specs for the standard views of a projection, named after their directions."""
    specs = [{'id': direction, 'direction': direction} for direction in ARRANGEMENTS[projection]]
    return specs + ([{'id': 'iso', 'direction': 'iso'}] if iso else [])


_OPENING_VIEW = {(1, 0, 0): 'right', (-1, 0, 0): 'left', (0, 1, 0): 'back', (0, -1, 0): 'front', (0, 0, 1): 'top', (0, 0, -1): 'bottom'}


def _views_for_blind_holes(extraction, specs):
    """Extra standard views for blind holes that open on a side none of `specs` looks at (a hole in the right face with front, top and left
    views): a blind hole is a circle, so its centre is located, only from the side it opens on."""
    from mtstudio.kernel.drawing_dimensions import collect_coordinates
    have = [VIEW_DIRECTIONS[s['direction']][0] for s in specs if s['direction'] != 'iso']
    added = []
    for item in collect_coordinates(extraction):
        opens = item.get('opens')
        name = _OPENING_VIEW.get(tuple(round(c) for c in opens)) if opens else None
        if name is None or any(abs(a - b) > 1e-6 for a, b in zip(opens, map(float, tuple(round(c) for c in opens)))):
            continue
        if any(sum(a * b for a, b in zip(n, opens)) > 1e-9 for n in have):
            continue
        added.append({'id': name if name not in {s['id'] for s in specs} else f'{name}2', 'direction': name})
        have.append(VIEW_DIRECTIONS[name][0])
    return added


_GEOMETRY = []                    # [(outer, children, store)], most recently used last
_GEOMETRY_LOCK = threading.Lock()
GEOMETRY_ENTRIES = 6


def _shape_parts(shape):
    """The shape as (its own placement, the shapes it is made of): a compound's children, or the shape itself."""
    from OCP.TopAbs import TopAbs_COMPOUND
    from OCP.TopoDS import TopoDS_Iterator
    if shape.ShapeType() != TopAbs_COMPOUND:
        return None, [shape]
    children, it = [], TopoDS_Iterator(shape)
    while it.More():
        children.append(it.Value())
        it.Next()
    return (shape.Location(), shape.Orientation()), children


def geometry_store(shape):
    """A dict kept for this exact geometry across sheets: drawing it again (an edited drawing, a layout retry, Bake, an
    export) reuses its hidden-line projections and section cuts instead of asking Open CASCADE again. Shapes are never
    changed after they are made (geometry_kernel.build_shape), and an entry holds its shapes, so a match is the same
    geometry, never a new shape at a freed address."""
    outer, children = _shape_parts(shape)
    with _GEOMETRY_LOCK:
        for i, (kept_outer, kept, store) in enumerate(_GEOMETRY):
            if len(kept) != len(children) or (kept_outer is None) != (outer is None):
                continue
            if outer is not None and not (kept_outer[0].IsEqual(outer[0]) and kept_outer[1] == outer[1]):
                continue
            if all(a.IsEqual(b) for a, b in zip(kept, children)):
                _GEOMETRY.append(_GEOMETRY.pop(i))
                return store
        store = {}
        _GEOMETRY.append((outer, children, store))
        if len(_GEOMETRY) > GEOMETRY_ENTRIES:
            _GEOMETRY.pop(0)
        return store


FAST_HLR_SOLIDS = 120   # from this many solids a drawing view uses the mesh hidden-line algorithm (FoldingScooter, 421 solids: 8.2 s -> 1.1 s, same extent)


def _solid_count(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    explorer, count = TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More() and count < FAST_HLR_SOLIDS:
        count += 1
        explorer.Next()
    return count


def project_view(compound, view, deflection, hidden=True, remember=True):
    """Visible, hidden and tangent polylines of one view, in view coordinates (metres). With `remember`, the result is
    kept for this geometry (geometry_store) and shared: callers must not change it."""
    if remember:
        key = (view if isinstance(view, str) else (tuple(view[0]), tuple(view[1])), deflection, bool(hidden))
        views = geometry_store(compound).setdefault('views', {})
        if key not in views:
            views[key] = project_view(compound, view, deflection, hidden, remember=False)
        return views[key]
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_drawing import _polylines
    normal, xdir = VIEW_DIRECTIONS[view] if isinstance(view, str) else view
    projector = HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*xdir)))
    if _solid_count(compound) >= FAST_HLR_SOLIDS:   # a big assembly: hidden lines on the mesh (HLRBRep_PolyAlgo), 3 to 8 times faster
        from OCP.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
        from mtstudio.kernel.kernel_options import triangulate
        triangulate(compound, deflection, 0.3)
        algo = HLRBRep_PolyAlgo(compound)
        algo.Projector(projector)
        algo.Update()
        hlr = HLRBRep_PolyHLRToShape()
        hlr.Update(algo)
    else:
        algo = HLRBRep_Algo()
        algo.Add(compound)
        algo.Projector(projector)
        algo.Update()
        algo.Hide()
        hlr = HLRBRep_HLRToShape(algo)
    lines = lambda compounds: sum((_polylines(c, deflection) for c in compounds), [])
    visible = lines([hlr.VCompound(), hlr.OutLineVCompound()])
    hidden_lines = lines([hlr.HCompound(), hlr.OutLineHCompound()]) if hidden else []
    return {'visible': visible, 'tangent': lines([hlr.Rg1LineVCompound()]),
            'hidden': [line for line in hidden_lines if not _covered(line, visible, deflection * 4)]}


def _covered(line, visible, tolerance):
    """True when every point of `line` lies on a visible line: a hidden edge right behind a visible one (the
    far rim of a through hole seen end-on) is not drawn, since the visible line takes precedence (ISO 128-20)."""
    cell = max(tolerance * 8, 1e-9)
    grid = getattr(_covered, '_grid', None)
    if grid is None or grid[0] is not visible:
        index = {}
        for poly in visible:
            for a, b in zip(poly, poly[1:]):
                for gx in range(int(math.floor(min(a[0], b[0]) / cell)), int(math.floor(max(a[0], b[0]) / cell)) + 1):
                    for gy in range(int(math.floor(min(a[1], b[1]) / cell)), int(math.floor(max(a[1], b[1]) / cell)) + 1):
                        index.setdefault((gx, gy), []).append((a, b))
        _covered._grid = grid = (visible, index)
    index = grid[1]

    def near(p):
        for seg in index.get((int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell))), ()):
            (ax, ay), (bx, by) = seg
            dx, dy = bx - ax, by - ay
            length2 = dx * dx + dy * dy
            t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2))
            if math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy) <= tolerance:
                return True
        return False
    samples = list(line) + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(line, line[1:])]
    return bool(samples) and all(near(p) for p in samples)


def _extent(view):
    pts = [p for key in ('visible', 'tangent', 'hidden') for line in view[key] for p in line]
    if not pts:
        return 0.0, 0.0, 0.0, 0.0
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


HATCH_SPACING = 3.0  # mm between hatch lines (ISO 128-50)
DIM_ROOM = 14.0     # paper room beside a view for its overall dimension (mm)
VIEW_GAP = 22.0     # paper gap between adjacent views, which also holds the dimensions between them


def arrange(extents, specs, projection, scale, iso_scale=None, iso_corner='above', gap=None):
    """Paper rectangles (x0, y0, x1, y1) of each view, keyed by view id, relative to the front view's lower-left
    corner. Principal views sit on a grid around the front view (GRID); the isometric view, if any, goes in a free
    quadrant on the right, above or below the front view's row."""
    grid = GRID[projection]
    VIEW_GAP = gap or globals()['VIEW_GAP']
    principal = [s for s in specs if s['direction'] != 'iso']
    size = {s['id']: ((extents[s['id']][2] - extents[s['id']][0]) * 1000 * scale,
                      (extents[s['id']][3] - extents[s['id']][1]) * 1000 * scale) for s in principal}
    widths, heights = {}, {}
    for spec in principal:
        column, row = grid[spec['direction']]
        w, h = size[spec['id']]
        widths[column] = max(widths.get(column, 0.0), w)
        heights[row] = max(heights.get(row, 0.0), h)
    x = {0: 0.0, -1: -VIEW_GAP - widths.get(-1, 0.0)}
    x[1] = widths.get(0, 0.0) + VIEW_GAP
    x[2] = x[1] + (widths[1] + VIEW_GAP if 1 in widths else 0.0)
    y = {0: 0.0, 1: heights.get(0, 0.0) + VIEW_GAP, -1: -VIEW_GAP - heights.get(-1, 0.0)}
    rects = {}
    for spec in principal:
        column, row = grid[spec['direction']]
        w, h = size[spec['id']]
        top = y[row] + (heights[row] - h if row < 0 else 0.0)        # views below the front view hang from its row
        rects[spec['id']] = (x[column], top, x[column] + w, top + h)
    for spec in specs:
        if spec['direction'] != 'iso':
            continue
        e = extents[spec['id']]
        iw, ih = (e[2] - e[0]) * 1000 * iso_scale, (e[3] - e[1]) * 1000 * iso_scale
        right = x[1] if 1 in widths else widths.get(0, 0.0) + VIEW_GAP
        if 1 not in widths and 2 in widths:
            right = x[2]
        if iso_corner == 'above':
            bottom = heights.get(0, 0.0) + VIEW_GAP
        else:
            bottom = -VIEW_GAP - ih
        rects[spec['id']] = (right, bottom, right + iw, bottom + ih)
    return rects


def _bounds(rects, pad):
    xs0, ys0, xs1, ys1 = zip(*rects.values())
    return min(xs0) - pad, min(ys0) - pad, max(xs1) + pad, max(ys1) + pad


def _overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def place_views(rects, area, keep_out, pad=None, corner=False):
    """Shift the arrangement into `area` (x0, y0, x1, y1) clear of the `keep_out` rectangle (the title
    block). Tries the centre of the area, then the centre of the part above the keep-out, then the part to
    its left. Returns (dx, dy) or None when the views do not fit."""
    DIM_ROOM = pad or globals()['DIM_ROOM']
    b = _bounds(rects, DIM_ROOM)
    w, h = b[2] - b[0], b[3] - b[1]
    candidates = [area, (area[0], keep_out[3] + 2, area[2], area[3]), (area[0], area[1], keep_out[0] - 2, area[3])]
    for region in candidates:
        if region[2] - region[0] < w or region[3] - region[1] < h:
            continue
        dx = (region[0] + region[2]) / 2 - (b[0] + b[2]) / 2
        dy = (region[1] + region[3]) / 2 - (b[1] + b[3]) / 2
        if corner:                          # leave the free space in one piece, to the right and below
            dx, dy = region[0] - b[0], region[3] - b[3]
        moved = [(r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy) for r in rects.values()]
        padded = [(r[0] - DIM_ROOM, r[1] - DIM_ROOM, r[2] + DIM_ROOM, r[3] + DIM_ROOM) for r in moved]
        if not any(_overlaps(r, keep_out) for r in padded):
            return dx, dy
    return None


# ---------------------------------------------------------------- dimensions (ISO 129-1 presentation)
ARROW_LENGTH, ARROW_ANGLE = 3.0, 15.0
EXT_GAP, EXT_OVERSHOOT = 1.0, 2.0


def arrowhead(out, tip, direction, role, layer='dimension'):
    """A filled closed arrowhead (ISO 129-1, 15 degrees) at `tip`, pointing along `direction`."""
    dx, dy = direction
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    half = ARROW_LENGTH * math.tan(math.radians(ARROW_ANGLE))
    bx, by = tip[0] - ux * ARROW_LENGTH, tip[1] - uy * ARROW_LENGTH
    out.polygon([tip, (bx - uy * half, by + ux * half), (bx + uy * half, by - ux * half)], layer, role)


def linear_dimension(out, a, b, offset, value_mm, narrow, role, text_size=3.5, decimals=1):
    """A dimension between paper points a and b, its line `offset` mm to the left of a->b (positive offset
    puts it below a left-to-right pair, as the y axis points up). Text sits above the line, readable from the
    bottom or the right of the sheet (ISO 129-1 method 1)."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return
    ux, uy = dx / length, dy / length
    nx, ny = uy, -ux                                   # normal on the right of a->b
    words = format_mm(value_mm, decimals)
    upright = out.upright and abs(uy) > 1e-6           # ASME: a size beside a slanted or an upright line still reads from the bottom
    pa = (ax + nx * offset, ay + ny * offset)
    pb = (bx + nx * offset, by + ny * offset)
    sign = 1 if offset >= 0 else -1
    for base, foot in ((a, pa), (b, pb)):
        start = (base[0] + nx * EXT_GAP * sign, base[1] + ny * EXT_GAP * sign)
        end = (foot[0] + nx * EXT_OVERSHOOT * sign, foot[1] + ny * EXT_OVERSHOOT * sign)
        out.line(start, end, narrow, 'dimension', role)
    wide = text_width(words, text_size)
    pieces = broken_line(pa, pb, (ux, uy), wide, text_size) if upright else None
    for piece in pieces or ((pa, pb),):
        out.line(*piece, narrow, 'dimension', role)
    arrowhead(out, pa, (-ux, -uy), role)
    arrowhead(out, pb, (ux, uy), role)
    if upright:
        away = 0.0 if pieces else beside((nx, ny), wide, text_size) * sign
        out.text(((pa[0] + pb[0]) / 2 + nx * away, (pa[1] + pb[1]) / 2 + ny * away - text_size / 2), words, text_size, 'dimension', role, anchor='middle')
        return
    angle = math.degrees(math.atan2(uy, ux))
    if angle <= -90 or angle > 90:                     # keep text readable from the bottom or the right
        angle += 180 if angle <= -90 else -180
    up = (-math.sin(math.radians(angle)), math.cos(math.radians(angle)))
    mid = ((pa[0] + pb[0]) / 2 + up[0] * 1.0, (pa[1] + pb[1]) / 2 + up[1] * 1.0)
    out.text(mid, words, text_size, 'dimension', role, anchor='middle', rotate=angle)


def format_mm(value, decimals=1):
    text = f'{value:.{decimals}f}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


# ---------------------------------------------------------------- composing a sheet
def several_parts(meshes):
    """Whether the model is an assembly: bodies of different parts, or bought parts with others. One part of several bodies is a detail drawing."""
    from mtstudio.kernel.mesh_origin import chain_of, top_link
    parts = [mesh for mesh in meshes if not mesh.get('reference_only') and 'Weld size' not in (mesh.get('properties') or {})]
    numbers = {(mesh.get('properties') or {}).get('Part number') for mesh in parts} - {None, ''}
    placed = {link['instance_path'] for link in (top_link(mesh) for mesh in parts if chain_of(mesh)) if link}
    return len(parts) > 1 and (len(numbers) > 1 or len(placed) > 1)


def default_fields(name, meshes):
    from mtstudio.kernel.geometry_export import bom_groups
    materials = sorted({m.get('material') for m in meshes if m.get('material')})
    mass = sum(row['volume'] * row['quantity'] * (row['density'] or 0.0) for _, row in bom_groups([mesh for mesh in meshes if not mesh.get('reference_only')], listed=False))
    ident = ''.join(ch if ch.isalnum() else '-' for ch in name).strip('-').upper() or 'DRAWING'
    return {
        'drawing.id': ident, 'drawing.revision': 'A', 'drawing.date': datetime.date.today().isoformat(), 'drawing.language': 'en',
        'drawing.title': name, 'drawing.subtitle': '', 'drawing.owner': '', 'drawing.drawnBy': '', 'drawing.approvedBy': '',
        'drawing.documentType': 'Assembly drawing' if several_parts(meshes) else 'Detail drawing', 'drawing.status': 'Draft', 'drawing.reference': '',
        'sheet.number': '1/1', 'sheet.units': 'mm', 'sheet.generalTolerance': 'ISO 2768-m',
        'part.material': ', '.join(materials) or '-',
        'part.mass': (f'{mass:.3g} kg' if mass >= 0.1 else f'{mass * 1000:.3g} g') if mass else '-',
    }


def _already_said(note, typed):
    """Whether a note of the drawing's own already gives the sheet thickness this automatic note states ("Material thickness 4 mm, black")."""
    said = re.fullmatch(r'Sheet thickness (\S+) mm\.', note)
    return bool(said) and any(re.search(rf'thickness:?\s+(?:of\s+|is\s+)?{re.escape(said[1])}\s*mm', str(text), re.IGNORECASE) for text in typed)


def wrap_text(text, size, room):
    """Lines of `text` that fit `room` mm at cap height `size`."""
    lines, line = [], ''
    for word in str(text).split():
        trial = f'{line} {word}'.strip()
        if line and text_width(trial, size) > room:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


NOTE_SIZE, NOTE_LEADING = 3.5, 6.0


def notes_layout(notes, width):
    """[(number, [lines])] of the general notes and their total height in mm, set in a column `width` wide."""
    rows = [(index, wrap_text(note, NOTE_SIZE, width - 7)) for index, note in enumerate(notes, 1)]
    count = sum(len(lines) for _, lines in rows)
    return rows, (count * NOTE_LEADING + 3.0) if rows else 0.0


TABLE_COLUMN = 21.0      # mm per value column of a station table
TABLE_GROUP = 2 * TABLE_COLUMN + 6.0
TABLE_GROUPS_PER_ROW = 2


def _table_widths(table):
    """The column widths (mm), each at least as wide as its (bold) heading."""
    widths = table.get('widths') or [TABLE_COLUMN] * len(table['columns'])
    return [max(width, 1.1 * text_width(str(name), NOTE_SIZE) + 2.5) for width, name in zip(widths, table['columns'])]


def tables_layout(tables):
    """Tables as blocks, each {'table', 'groups', 'tall', 'w', 'h'}, placed in free paper like a section view. A station table
    (numbers, two columns) is split into side-by-side groups so a long one stays short; a table of text (a bill of materials,
    a cut list) says its own `widths` and keeps one group unless it asks for more with `per_row`."""
    blocks = []
    for table in tables or ():
        rows = table['rows']
        per_row = table.get('per_row', 1 if table.get('widths') else TABLE_GROUPS_PER_ROW)
        tall = max(1, -(-len(rows) // per_row))
        groups = [rows[i:i + tall] for i in range(0, len(rows), tall)]
        width = sum(_table_widths(table))
        blocks.append({'table': table, 'groups': groups, 'tall': tall, 'w': len(groups) * (width + 6.0) - 6.0, 'h': (tall + 2) * NOTE_LEADING})
    return blocks


def _cell(value):
    return value if isinstance(value, str) else f'{value:.2f}'.rstrip('0').rstrip('.')


def draw_table(out, number, block, left, bottom):
    """One table with its lower-left corner at (left, bottom): a title, then for each group a header and its rows."""
    table, top = block['table'], bottom + block['h']
    widths = _table_widths(table)
    role = table.get('role') or f'table:{number}'
    out.text((left, top - NOTE_LEADING), table['title'], NOTE_SIZE, 'text', role, bold=True)
    for g, rows in enumerate(block['groups']):
        x = left + g * (sum(widths) + 6.0)
        edges = [x]
        for w in widths:
            edges.append(edges[-1] + w)
        for k, name in enumerate(table['columns']):
            text_x, anchor = (edges[k] + 1.0, 'start') if table.get('left') and table['left'][k] else (edges[k + 1] - 1.0, 'end')
            out.text((text_x, top - 2 * NOTE_LEADING), name, NOTE_SIZE, 'text', role, anchor=anchor, bold=True)
        out.line((x, top - 2 * NOTE_LEADING - 1.5), (edges[-1], top - 2 * NOTE_LEADING - 1.5), 0.18, 'text', role)
        for r, row in enumerate(rows):
            for k, value in enumerate(row):
                text_x, anchor = (edges[k] + 1.0, 'start') if (table.get('left') and table['left'][k]) else (edges[k + 1] - 1.0, 'end')
                out.text((text_x, top - (3 + r) * NOTE_LEADING), _cell(value), NOTE_SIZE, 'text', role, anchor=anchor)


def draw_notes(out, rows, left, bottom, height):
    """Numbered general notes in a column whose lower-left corner is (left, bottom), first note at the top."""
    y = bottom + height - NOTE_LEADING
    for number, lines in rows:
        out.text((left, y), f'{number}', NOTE_SIZE, 'text', f'note:{number}')
        for line in lines:
            out.text((left + 7, y), line, NOTE_SIZE, 'text', f'note:{number}')
            y -= NOTE_LEADING


def _without_flats(compound, asked, meshes, hand, spacing, cache, grow):
    """The flat patterns and their tables did not fit the sheet size or scale that was asked for: draw the sheet without them,
    and say so (a fixed sheet is never made to fail by content it did not ask for)."""
    result = compose_sheet(compound, **{**asked, 'meshes': meshes, 'hand': {**hand, 'flat': False}}, spacing=spacing, _cache=cache, _grow=grow)
    result['warnings'] = [*result['warnings'], 'The flat pattern did not fit this sheet and was left out: choose a larger sheet to see it']
    return result


def compose_sheet(compound, name, meshes=(), size='auto', orientation=None, projection='first', scale='auto',
                  hidden=True, iso=True, dimensions=True, fields=None, template=None, diagonal=None,
                  views=None, notes=(), sections=True, details=True, spacing=None, hand=None, hole_table=False, ordinate=False, references=(), toleranced=(), tables=(), _cache=None, _grow=True):
    """Lay out one drawing sheet of `compound`. `views` lists view specs ({id, direction, scale?, at?, hidden?,
    label?}; directions front, top, bottom, left, right, back, iso) and defaults to the standard views of the
    projection (with an isometric view when `iso`). `notes` are general notes, numbered above the title block; `tables` are tables of text of the drawing itself (its revisions).
    `spacing` widens the gaps between views and the room kept for dimensions (1.0 is the default; the sheet retries
    with more when its layout check finds errors). `_cache` shares the projections between those retries.
    Returns a dict with the paper size, the chosen scale, the views' paper rectangles, the zone edges and the display list."""
    cache = _cache if _cache is not None else {}
    asked = dict(name=name, meshes=meshes, size=size, orientation=orientation, projection=projection, scale=scale, hidden=hidden,
                 iso=iso, dimensions=dimensions, fields=fields, template=template, diagonal=diagonal, views=views, notes=notes,
                 sections=sections, details=details, hand=hand, hole_table=hole_table, ordinate=ordinate, references=references, toleranced=toleranced, tables=tables)
    hand = hand or {}
    standard = hand.get('standard', 'ISO')
    template, series = template or title_block(standard), paper_series(standard)
    if projection not in ARRANGEMENTS:
        raise ValueError(f'Projection must be first or third, not {projection!r}')
    if compound is None or compound.IsNull():
        raise ValueError('There is no solid geometry to draw')
    specs = [dict(spec) for spec in views] if views else standard_views(projection, iso)
    mode = 'auto' if dimensions is True else (dimensions or 'none')
    extraction = None
    if mode == 'auto':                       # dimensions from the features of the build tree (MT_DRAWINGS.md 5)
        from mtstudio.kernel.drawing_dimensions import notes_of
        from mtstudio.kernel.drawing_features import extract
        if any(m.get('build') for m in meshes):
            if 'extraction' not in cache:
                cache['extraction'] = extract(list(meshes))
                cache['not_placed'] = []
                if toleranced:               # the sizes of the model that have a tolerance, each with the part built a little larger in that size (DM-156)
                    from mtstudio.kernel.drawing_tolerances import mark, settle
                    cache['not_placed'] = [row for row in toleranced if not row.get('meshes') or not mark(cache['extraction'], extract(list(row['meshes'])), row)]
                    settle(cache['extraction'])
            extraction = cache['extraction']
        else:
            mode = 'overall'
    if extraction is not None and not any(spec.get('at') for spec in specs) and {spec['direction'] for spec in specs} - {'iso'} == set(ARRANGEMENTS[projection]):
        specs += _views_for_blind_holes(extraction, specs)       # the standard views, as listed by a new drawing: more are added where holes need them
    if not any(spec['direction'] == 'front' for spec in specs):
        raise ValueError('A drawing needs a front view: the other views are placed around it')
    for spec in specs:
        if spec['direction'] not in VIEW_DIRECTIONS:
            raise ValueError(f'Unknown view direction {spec["direction"]!r}')
    if diagonal is None:
        geometry = geometry_store(compound)
        if 'diagonal' not in geometry:
            from OCP.Bnd import Bnd_Box
            from OCP.BRepBndLib import BRepBndLib
            from mtstudio.kernel.occ_compat import bbox_limits
            box = Bnd_Box()
            BRepBndLib.AddOptimal_s(compound, box, False, False)
            corners = bbox_limits(box)
            geometry['diagonal'] = math.dist(corners[:3], corners[3:])
        diagonal = geometry['diagonal']
    deflection = max(diagonal * 0.0004, 1e-6)
    exploded = next((spec for spec in specs if spec.get('exploded')), None)
    if exploded is not None and 'exploded' not in cache:     # the components moved apart (drawing_exploded): their own compound
        from mtstudio.kernel import drawing_exploded as dx_
        from mtstudio.kernel.geometry_export import _shapes
        made, _ = dx_.components(list(meshes))
        moved = dx_.offsets(list(meshes), made)
        index_of = {id(m): i for i, m in enumerate(meshes)}
        shapes = {index_of[id(m)]: shape for m, shape in _shapes(list(meshes))[0]}
        cache['exploded'] = {'compound': dx_.exploded_compound(shapes, moved), 'moved': moved}
    if 'projected' not in cache:
        cache['projected'] = {spec['id']: project_view(cache['exploded']['compound'] if spec.get('exploded') else compound, spec['direction'], deflection,
                                                       spec.get('hidden', hidden) and spec['direction'] != 'iso') for spec in specs}
    projected = cache['projected']
    extents = {key: _extent(view) for key, view in projected.items()}
    iso_specs = [spec for spec in specs if spec['direction'] == 'iso']
    has_iso = bool(iso_specs)
    fixed_iso = parse_scale(iso_specs[0]['scale']) if has_iso and iso_specs[0].get('scale') else None
    values = dict(default_fields(name, list(meshes)))
    values.update({k: v for k, v in (fields or {}).items() if v is not None})
    warnings = []
    resolved_references = []                 # dimensions between named faces (MT_DRAWINGS.md 5.3), looked up in the finished solids
    if references and extraction is not None:
        from mtstudio.kernel import face_names as fn
        if 'faces' not in cache:
            from mtstudio.kernel.geometry_kernel import build_shape
            named = []
            for mesh in meshes:
                if mesh.get('build'):
                    try:
                        named += fn.name_faces(build_shape(mesh['build']), mesh.get('label') or 'part')
                    except Exception:
                        pass
            cache['faces'] = named
        for reference in references:
            ends = []
            for key in ('a', 'b'):
                info, how = fn.resolve(cache['faces'], {'name': reference[key]})
                ends.append((info, how))
            resolved_references.append({'id': reference['id'], 'names': (reference['a'], reference['b']),
                                        'ends': [(fn.plane_coordinate(i) if i else None, i['point'] if i else None) for i, _ in ends]})
    view_breaks = {}                         # a long part's empty middle left out (MT_DRAWINGS.md 6, broken views)
    if extraction is not None and (hand.get('broken') or hand.get('breaks', True)):
        from mtstudio.kernel import drawing_breaks as db
        if 'broken' not in cache:
            plans = db.plan_breaks(extraction, projected, specs, VIEW_DIRECTIONS, hand.get('broken') or ())
            cache['broken_plans'] = plans
            cache['broken'] = {spec['id']: [lb for lb in (db.local_break(p, spec['direction'], VIEW_DIRECTIONS) for p in plans) if lb]
                               for spec in specs if spec['direction'] != 'iso'}
        view_breaks = {key: value for key, value in cache['broken'].items() if value}
        if view_breaks:
            projected = {key: (db.squeeze_view(view, view_breaks[key]) if key in view_breaks else view) for key, view in projected.items()}
            extents = {key: _extent(view) for key, view in projected.items()}
    factor = spacing if spacing else 1.0
    gap, pad = (30.0 * factor, 26.0 * factor) if mode == 'auto' else (VIEW_GAP, DIM_ROOM)
    cuts = cache.get('cuts', [])             # sections the redraw test asks for (MT_DRAWINGS.md 6)
    hand_sections, hand_details, hand_aux = hand.get('sections') or [], hand.get('details') or [], hand.get('aux') or []
    if extraction is None and (hand_sections or hand_details or hand_aux):   # they are cut from the measured part: say so rather than drop them
        asked = ([f'section {str(h.get("letter") or "").upper()}' for h in hand_sections] + [f'detail {str(d.get("letter") or "").upper()}' for d in hand_details]
                 + [f'view {str(a.get("letter") or "").upper()}' for a in hand_aux])
        warnings.append(f'{", ".join(asked)[:1].upper() + ", ".join(asked)[1:]} not drawn: sections, details and auxiliary views are made from the measured part, which '
                        'this sheet does not measure (dimensions overall or off); use dimensions auto to draw them')
    if extraction is not None and (sections or hand_sections) and 'cuts' not in cache:
        from mtstudio.kernel.drawing_dimensions import ViewFrame, hidden_coordinates
        from mtstudio.kernel.drawing_sections import SECTION_VIEW, build_section, plan_sections
        plans = [{'axis': h['axis'], 'value': h['value'], 'keep': SECTION_VIEW[h['axis']][1], 'items': [], 'letter': h['letter'],
                  'parent': h['parent']} for h in hand_sections]
        if sections:
            dry = {sid: ViewFrame(sid, spec['direction'], VIEW_DIRECTIONS[spec['direction']], (0, 0, 1, 1), extents[sid], 1.0, projected[sid],
                                  breaks=view_breaks.get(sid, ()))
                   for spec in specs if spec['direction'] != 'iso' for sid in [spec['id']]}
            written = {(p['axis'], round(p['value'], 6)) for p in plans}
            plans += [p for p in plan_sections(extraction, hidden_coordinates(extraction, dry)) if (p['axis'], round(p['value'], 6)) not in written]
        reserved = {p['letter'] for p in plans if p.get('letter')} | {d['letter'] for d in hand_details} | {a['letter'] for a in hand_aux}
        made = geometry_store(compound).setdefault('sections', {})
        for plan in plans:
            section_key = (plan['axis'], plan['value'], deflection, 10 * diagonal + 1.0)
            if section_key not in made:
                made[section_key] = build_section(compound, plan, deflection, 10 * diagonal + 1.0)
            built = dict(made[section_key]) if made[section_key] else None     # a copy: the sheet adds its letter and plan
            if built:
                if not plan.get('letter'):
                    plan['letter'] = next(chr(c) for c in range(65, 91) if chr(c) not in reserved)
                    reserved.add(plan['letter'])
                built['letter'] = plan['letter']
                built['plan'] = plan
                cuts.append(built)
            elif plan.get('parent'):
                warnings.append(f'Section {plan["letter"]} at {plan["axis"]} {plan["value"] * 1000:g} mm misses the part and is not drawn')
        cache['cuts'] = cuts
    if extraction is not None and 'auxes' not in cache:       # views square-on to inclined holes and faces
        from mtstudio.kernel import drawing_aux as da
        principal = [(spec['id'], *VIEW_DIRECTIONS[spec['direction']]) for spec in specs if spec['direction'] != 'iso']
        taken = {c['letter'] for c in cuts} | {d['letter'] for d in hand_details} | {h['letter'] for h in hand_sections}
        built_aux = []
        mate_axes = []
        if hand.get('interfaces', True) and hand.get('bom', True):         # mate offsets along inclined axes want a view that shows them
            from mtstudio.kernel import drawing_fabrication as dfab_early
            from mtstudio.kernel.drawing_features import axis_of
            from mtstudio.kernel.geometry_export import bom_groups
            early = [m for m in meshes if not (isinstance(m.get('sheet'), dict) and m['sheet'].get('flat'))]
            groups = bom_groups(early) if early else []
            if len(groups) > 1:
                mate_axes = [m['axis'] for m in dfab_early.mate_records(early, groups) if abs(m['offset']) > 1e-9 and axis_of(m['axis']) is None]
        for plan in da.plan_auxiliary(extraction, hand_aux, hand.get('auxiliary', True), principal, taken, mate_axes):
            parent = next((p for p in principal if p[0] == plan['parent']), None)
            if parent is None:
                warnings.append(f'Auxiliary view {plan["letter"]}: view {plan["parent"]} is not on the sheet')
                continue
            built = da.build_auxiliary(compound, plan, parent[1:], deflection)
            if built:
                built_aux.append(built)
        cache['auxes'] = built_aux
    auxes = cache.get('auxes', [])
    cuts, auxes = list(cuts), list(auxes)    # this sheet's own lists: a view left out for room stays in the cache for a larger sheet
    notes = [str(note) for note in notes or () if str(note).strip()]
    for plan in (cache.get('broken_plans') or []) if view_breaks else []:      # a row with its middle left out says how many there are
        pattern = plan.get('pattern')
        if pattern and pattern['what'] != 'holes':
            notes.append(f'{pattern["count"]} equal {pattern["what"]} at {pattern["pitch"] * 1000:g} mm pitch along {plan["axis"]}; '
                         'the middle of the row is left out of the views.')
    if extraction:
        notes = [*notes, *[note for note in notes_of(extraction) if note not in notes and not _already_said(note, notes)]]
    note_rows, note_height = notes_layout(notes, template['width'])
    sheet_tables = [*tables, *(extraction.get('tables') or () if extraction else ())]
    if extraction and hole_table:   # tag every hole and list them
        from mtstudio.kernel.drawing_features import hole_table_for
        listed = hole_table_for(extraction)
        if listed:
            sheet_tables.append(listed)
    from mtstudio.kernel import drawing_fabrication as dfab
    bom_lines, flats, mates = [], [], []     # assembly, weldment and sheet-metal content (MT_DRAWINGS.md 7)
    # a flat pattern that is itself a body of the model is the same part as the folded one: not a second line of the bill
    parts = [m for m in meshes if not (isinstance(m.get('sheet'), dict) and m['sheet'].get('flat'))]
    if parts and hand.get('bom', True):
        from mtstudio.kernel.geometry_export import bom_groups
        bom_lines = dfab.component_groups(parts) if hand.get('bom') == 'components' else bom_groups(parts)
        if len(bom_lines) > 1:
            sheet_tables.append(dfab.bom_table(parts, bom_lines, limit=48 if hand.get('bom') == 'components' else 34))
            mates = dfab.mate_records(parts, bom_lines) if hand.get('interfaces', True) else []
            interfaces, interface_warnings = (dfab.interface_table(parts, bom_lines, mates, memo=geometry_store(compound).setdefault('meets', {}))
                                              if hand.get('interfaces', True) else (None, []))
            warnings.extend(interface_warnings)
            if interfaces:
                sheet_tables.append(interfaces)
        else:
            bom_lines = []
        if hand.get('sequence'):                 # the assembly sequence: components in build order, how each is placed, its screws
            from mtstudio.kernel import drawing_exploded as dx_
            sheet_tables.append(dx_.sequence_table(parts, dx_.components(parts)[0]))
        if hand.get('bom') != 'components':      # a general assembly: the frame's welds and cut list are on the frame's own drawing
            sheet_tables.extend(dfab.weldment_tables(meshes))
    if meshes and hand.get('flat', True) and len(parts) == len(meshes):      # a model that draws its own flat pattern needs no second one
        flats = dfab.flat_patterns(meshes)
        for flat in flats:
            sheet_tables.extend(flat['tables'])
    table_blocks = tables_layout(sheet_tables)

    def attempt(paper, orient, scale_value):
        width, height, orient = sheet_box(paper, orient)
        fx0, fy0, fx1, fy1 = frame_rect(width, height, paper)
        keep = (fx1 - template['width'], fy0, fx1, fy0 + title_block_height(template) + (note_height + 2 if note_height else 0))
        area = (fx0 + 4, fy0 + 4, fx1 - 4, fy1 - 4)
        corners = ('below', 'above') if projection == 'first' else ('above', 'below')
        # the isometric view at its own scale, or at the sheet scale when it fits, otherwise the next smaller scales
        grow = 4 if has_iso and iso_specs[0].get('exploded') else 1     # an exploded view is the sheet's main picture: up to two scales larger
        iso_scales = ([fixed_iso] if fixed_iso else [s for s in STANDARD_SCALES if s <= scale_value * grow][:3 + (grow > 1) * 2]) if has_iso else [None]
        offset, rects, iso_scale, extras = None, {}, None, {}
        for iso_scale in iso_scales:
            for corner in corners if has_iso else ('above',):
                rects = arrange(extents, specs, projection, float(scale_value), float(iso_scale) if iso_scale else None, corner, gap)
                offset = place_views(rects, area, keep, pad, corner=bool(cuts or auxes))
                extras = fit_sections(rects, offset, scale_value, area, keep) if offset is not None else None
                if offset is not None and extras is not None:
                    break
                offset = None
            if offset is not None:
                break
        if offset is None and has_iso:          # the isometric view in any free spot left by the views and tables, at this scale or up
            # to three smaller, before dropping it (RoadBike: the bike's iso was left out of a half-empty A2: it only tried the corner)
            rects = arrange(extents, [s for s in specs if s['direction'] != 'iso'], projection, float(scale_value), gap=gap)
            offset = place_views(rects, area, keep, pad, corner=bool(cuts or auxes))
            extras = fit_sections(rects, offset, scale_value, area, keep) if offset is not None else None
            iso_scale = None
            if extras is None:
                offset = None
            else:
                from mtstudio.kernel.drawing_sections import find_spot
                dx, dy = offset
                taken = ([(r[0] + dx - pad, r[1] + dy - pad, r[2] + dx + pad, r[3] + dy + pad) for r in rects.values()] + [keep]
                         + [(r[0] - 6.0, r[1] - 12.0, r[2] + 6.0, r[3] + 6.0) for r in extras.values()])
                e = extents[iso_specs[0]['id']]
                for candidate in [fixed_iso] if fixed_iso else [v for v in STANDARD_SCALES if v <= scale_value * grow][:5]:
                    w, h = (e[2] - e[0]) * float(candidate) * 1000, (e[3] - e[1]) * float(candidate) * 1000
                    spot = find_spot(w + 2 * pad, h + 2 * pad + 10.0, taken, area)
                    if spot is not None:
                        rects = dict(rects)
                        rects[iso_specs[0]['id']] = (spot[0] + pad - dx, spot[1] + pad + 10.0 - dy, spot[0] + pad + w - dx, spot[1] + pad + 10.0 + h - dy)
                        iso_scale = candidate
                        break
        return None if offset is None else (width, height, orient, rects, offset, iso_scale, extras)

    def fit_sections(rects, offset, scale_value, area, keep):
        """Free paper for each section and auxiliary view, beside the placed views: {letter: rect} or None when one does not fit."""
        if not (cuts or auxes or flats or table_blocks):
            return {}
        from mtstudio.kernel.drawing_sections import find_spot
        dx, dy = offset
        margin = pad
        obstacles = [(r[0] + dx - margin, r[1] + dy - margin, r[2] + dx + margin, r[3] + dy + margin) for r in rects.values()] + [keep]
        found = {}
        for cut in [*cuts, *auxes, *flats]:
            e = cut['extent']
            s = float(scale_value) * 1000
            w, h = (e[2] - e[0]) * s, (e[3] - e[1]) * s
            spot = find_spot(w + 2 * margin, h + 2 * margin + 10.0, obstacles, area)
            if spot is None:
                return None
            obstacles.append(spot)
            found[cut['letter']] = (spot[0] + margin, spot[1] + margin + 10.0, spot[0] + margin + w, spot[1] + margin + 10.0 + h)
        for number, block in enumerate(table_blocks, 1):
            spot = find_spot(block['w'] + 12.0, block['h'] + 12.0, obstacles, area)
            if spot is None:
                return None
            obstacles.append(spot)
            found[f'table:{number}'] = (spot[0] + 6.0, spot[1] + 6.0, spot[0] + 6.0 + block['w'], spot[1] + 6.0 + block['h'])
        return found

    floors = {}

    def legible_floor(paper, orient):
        """The smallest scale the sheet may take to make room for section views, auxiliary views and tables: one standard step below
        the largest scale at which the main views fit on their own. Past it the extras are left out instead, so the part itself stays
        readable (bug 2026-11-23: with its tables gone a housing kept three sections on A4 by going to 1:200, under 1 mm a feature)."""
        key = (paper, orient)
        if key not in floors:
            kept = (cuts[:], auxes[:], table_blocks[:])
            cuts[:], auxes[:], table_blocks[:] = [], [], []
            try:
                alone = next((value for value in STANDARD_SCALES if attempt(paper, orient, value)), None)
            finally:
                cuts[:], auxes[:], table_blocks[:] = kept
            floors[key] = None if alone is None else STANDARD_SCALES[min(STANDARD_SCALES.index(alone) + 1, len(STANDARD_SCALES) - 1)]
        return floors[key]

    def best(paper, orient):
        if scale != 'auto':
            choices = [parse_scale(scale)]
        else:
            floor = legible_floor(paper, orient) if (cuts or auxes or table_blocks) else None
            choices = [value for value in STANDARD_SCALES if floor is None or value >= floor]
        for value in choices:
            found = attempt(paper, orient, value)
            if found:
                return value, found
        return None, None

    def choose(asked_size):
        """(size, scale, layout) for the sheet asked for, or None when nothing fits."""
        if asked_size == 'auto':             # A4 when the part fits at full size or larger, otherwise A3
            for paper in series[:2]:
                value, found = best(paper, orientation)
                if found and (value >= 1 or paper == series[1]):
                    return paper, value, found
            for paper in series[2:]:
                value, found = best(paper, orientation)
                if found:
                    return paper, value, found
            return None
        value, found = best(asked_size, orientation)
        return (asked_size, value, found) if found else None

    # Section views, auxiliary views and tables keep a fixed margin and title (and a table its size) at any scale, so a sheet
    # with many of them can fit at no scale at all (bug 2026-11-22: a moulded cup refused A3 to A1 "down to 1:1000"). Rather than
    # refusing the drawing, leave out the extras that matter least, one at a time, and say so: the automatic auxiliary views
    # first, then the tables of curve points (the biggest first), then the other tables, then the automatic sections, and the
    # views written in the drawing last. A section is the most useful of them (a housing's seal seat), so it outlasts the tables.
    def droppable():
        written_aux = {h['letter'] for h in hand_aux}
        curve_tables = sorted((b for b in table_blocks if str(b['table'].get('title') or '').startswith('CURVED')), key=lambda b: -b['w'] * b['h'])
        order = [('aux', a) for a in reversed(auxes) if a['plan'].get('letter') not in written_aux]
        if curve_tables:                    # all at once: a few of a part's curve tables are no more use than none, and one try per table was slow
            order.append(('curves', curve_tables))
        order += [('table', b) for b in reversed(table_blocks) if not any(b is c for c in curve_tables)]
        order += [('section', c) for c in reversed(cuts) if not c['plan'].get('parent')]
        order += [('aux', a) for a in reversed(auxes) if a['plan'].get('letter') in written_aux]
        order += [('section', c) for c in reversed(cuts) if c['plan'].get('parent')]
        return order

    chosen, left_out = choose(size), []
    if chosen and size != 'auto' and scale == 'auto' and mode == 'auto' and chosen[1] < Fraction(1, 2):
        # A small sheet that was asked for, and the room kept for sizes pushes the part to 1:5 or smaller (a 60 mm block on A4 was drawn 12 mm wide):
        # with the views closer together it may take a larger scale. Kept only when it does.
        wide = gap, pad
        gap, pad = gap * 0.6, pad * 0.6
        floors.clear()
        closer = choose(size)
        if closer and closer[1] > chosen[1]:
            chosen = closer
        else:
            gap, pad = wide
            floors.clear()
    while chosen is None and (cuts or auxes or table_blocks):
        kind, item = droppable()[0]
        if kind == 'aux':
            auxes.remove(item)
            left_out.append(f'auxiliary view {item["letter"]}')
        elif kind == 'section':
            cuts.remove(item)
            left_out.append(f'section {item["letter"]}-{item["letter"]}')
        elif kind == 'curves':
            table_blocks[:] = [b for b in table_blocks if not any(b is c for c in item)]
            left_out.append(f'{len(item)} table{"s" if len(item) > 1 else ""} of curve points')
        else:
            table_blocks[:] = [b for b in table_blocks if b is not item]
            left_out.append(f'the table {item["table"].get("title") or ""}'.strip())
        chosen = choose(size)
    if chosen is None:
        if flats:
            return _without_flats(compound, asked, meshes, hand, spacing, cache, _grow)
        if size == 'auto':
            raise ValueError(f'The views do not fit any sheet up to {series[-1]} at a standard scale')
        if scale != 'auto':
            raise ValueError(f'The views do not fit {size} at {scale}; choose a smaller scale or a larger sheet')
        raise ValueError(f'The views do not fit {size} at any standard scale down to 1:1000')
    if left_out:
        warnings.append(f'Left out for room on {chosen[0]}: {", ".join(left_out)}. Choose a larger sheet to show '
                        f'{"them" if len(left_out) > 1 else "it"}.')
    size, scale_value, found = chosen
    width, height, orientation, rects, (dx, dy), iso_scale, section_rects = found
    if has_iso and not any(spec['id'] in rects for spec in iso_specs):
        warnings.append('The isometric view was left out: it does not fit beside the principal views on this sheet')
    wide, narrow = line_group(size)

    values['sheet.size'] = size
    out = DisplayList(upright=standard == 'ASME')
    xs, ys = draw_frame(out, size, width, height)
    fx0, fy0, fx1, fy1 = frame_rect(width, height, size)
    values['sheet.scale'] = scale_label(scale_value) + (f' ({scale_label(iso_scale)})' if iso_scale and iso_scale != scale_value else '')
    draw_title_block(out, template, (fx1, fy0), values, projection)
    if note_rows:
        draw_notes(out, note_rows, fx1 - template['width'] + 1.2, fy0 + title_block_height(template) + 2, note_height)

    placed, by_id, frames = {}, {spec['id']: spec for spec in specs}, {}
    exploded_frame = None
    has_plan = any(spec['direction'] == 'top' for spec in specs)
    for view_id, rect in rects.items():
        spec = by_id[view_id]
        direction = spec['direction']
        s = float(iso_scale if direction == 'iso' else scale_value) * 1000
        e = extents[view_id]
        w, h = (e[2] - e[0]) * s, (e[3] - e[1]) * s
        x0, y0 = rect[0] + dx, rect[1] + dy
        if spec.get('at'):                   # a view placed by hand: its centre at the given sheet point
            x0, y0 = spec['at'][0] - w / 2, spec['at'][1] - h / 2
            if not (fx0 <= x0 and fy0 <= y0 and x0 + w <= fx1 and y0 + h <= fy1):
                warnings.append(f'View {view_id} placed at {tuple(spec["at"])} runs outside the drawing frame')
        place = lambda p, e=e, x0=x0, y0=y0, s=s: (x0 + (p[0] - e[0]) * s, y0 + (p[1] - e[1]) * s)
        role = 'view:' + view_id
        for line in projected[view_id]['hidden']:
            out.polyline([place(p) for p in line], narrow, 'hidden', role, 'dashed')
        for line in projected[view_id]['tangent']:
            out.polyline([place(p) for p in line], narrow, 'tangent', role)
        for line in projected[view_id]['visible']:
            out.polyline([place(p) for p in line], wide, 'visible', role)
        placed[view_id] = (x0, y0, x0 + w, y0 + h)
        # overall sizes, each shown once (ISO 129-1): length and height on the front view, depth on the view
        # from above (or from below when there is none). The full dimensioning rules replace this in phase 3.
        if direction != 'iso':
            from mtstudio.kernel.drawing_dimensions import ViewFrame
            frames[view_id] = ViewFrame(view_id, direction, VIEW_DIRECTIONS[direction], placed[view_id], e, s, projected[view_id],
                                        breaks=view_breaks.get(view_id, ()))
            if view_id in view_breaks:       # the two ends of the left-out stretch, as thin zigzags
                from mtstudio.kernel.drawing_breaks import break_lines
                for points in break_lines(placed[view_id], view_breaks[view_id], s, e):
                    out.polyline(points, narrow, 'tangent', role + ':break')
        overall = ()
        if mode == 'overall':
            overall = {'front': ('width', 'height'), 'top': ('height',)}.get(direction, ())
            if direction == 'bottom' and not has_plan:
                overall = ('height',)
        width_mm, height_mm = (e[2] - e[0]) * 1000, (e[3] - e[1]) * 1000
        if 'width' in overall and width_mm > 1e-6:
            linear_dimension(out, (x0, y0), (x0 + w, y0), 8.0, width_mm, narrow, role + ':width')
        if 'height' in overall and height_mm > 1e-6:
            linear_dimension(out, (x0 + w, y0), (x0 + w, y0 + h), 8.0, height_mm, narrow, role + ':height')
        if spec.get('exploded'):             # the exploded view carries the balloons (pins where each part was moved to)
            from mtstudio.kernel.drawing_dimensions import ViewFrame
            exploded_frame = ViewFrame(view_id, direction, VIEW_DIRECTIONS[direction], placed[view_id], e, s, projected[view_id])
        label = spec.get('label')
        if direction == 'iso' and iso_scale and iso_scale != scale_value:
            label = f'{label}  {scale_label(iso_scale)}' if label else scale_label(iso_scale)
        if label:
            out.text((x0 + w / 2, y0 - 7), label, 3.5, 'text', role + ':label', anchor='middle')
    geometry_rows = []
    geometry = hand.get('geometry', 'auto')        # a weldment's centre lines, centre-to-centre lengths and angles (drawing_weldment)
    if geometry is True or (geometry == 'auto' and len(meshes) > 1):
        from mtstudio.kernel import drawing_weldment as dw
        front = next((f for f in frames.values() if f.direction == 'front'), None)
        if front is not None and (geometry is True or dw.is_weldment(meshes)):
            if 'members' not in cache:
                cache['members'] = dw.member_axes(meshes)
            geometry_rows = dw.draw_geometry(out, front, cache['members'], narrow, linear_dimension, arrowhead)
    redraw = None
    from mtstudio.kernel.drawing_hand import balloon_items
    hand_items = balloon_items(hand.get('placed'), frames, parts, bom_lines)
    drawn_sections, drawn_auxiliary = [], []
    if extraction is not None:
        from mtstudio.kernel.drawing_dimensions import ViewFrame, annotate
        from mtstudio.kernel.drawing_sections import draw_cutting_plane, hatch_lines
        s = float(scale_value) * 1000
        for cut in cuts:                     # each section view: the cut part, its hatching, its title, and its cutting plane
            rect = section_rects[cut['letter']]
            e = cut['extent']
            name = f'{cut["letter"]}-{cut["letter"]}'
            frame = ViewFrame(name, cut['direction'], VIEW_DIRECTIONS[cut['direction']], rect, e, s,
                              {'visible': cut['visible'], 'tangent': cut['tangent'], 'hidden': []}, kind='section')
            frames[name] = frame
            role = 'view:' + name
            for line in cut['tangent']:
                out.polyline([frame.paper(p) for p in line], narrow, 'tangent', role)
            for line in cut['visible']:
                out.polyline([frame.paper(p) for p in line], wide, 'visible', role)
            for group in cut['groups']:              # each body its own angle and spacing (ISO 128-50)
                for a, b in hatch_lines(group['segments'], HATCH_SPACING * group['spacing_factor'] / s, group['angle']):
                    out.line(frame.paper(a), frame.paper(b), narrow, 'hatch', role + ':hatch')
            out.text(((rect[0] + rect[2]) / 2, rect[1] - 9.0), f'SECTION {name}', 5.0, 'text', role + ':label', anchor='middle', bold=True)
            parents = sorted((f for f in frames.values() if f.kind == 'view' and f.along(cut['axis'])),
                             key=lambda f: (f.id != cut['plan'].get('parent'),
                                            ('top', 'front', 'left', 'right', 'bottom', 'back').index(f.direction)
                                            if f.direction in ('top', 'front', 'left', 'right', 'bottom', 'back') else 9))
            if parents:
                draw_cutting_plane(out, parents[0], cut['plan'], cut['letter'], narrow, wide, arrowhead)
            drawn_sections.append({'name': name, 'axis': cut['axis'], 'value': cut['value'], 'rect': rect,
                                   'parent': parents[0].id if parents else None})
        keep_rect = (fx1 - template['width'], fy0, fx1, fy0 + title_block_height(template) + (note_height + 2 if note_height else 0))
        for aux in auxes:                    # each auxiliary view: the part seen square-on, its title and the view arrow on its parent
            rect = section_rects[aux['letter']]
            e = aux['extent']
            frame = ViewFrame(aux['letter'], 'aux', (aux['normal'], aux['xdir']), rect, e, s,
                              {'visible': aux['visible'], 'tangent': aux['tangent'], 'hidden': []}, kind='aux')
            frames[aux['letter']] = frame
            role = 'view:' + aux['letter']
            for line in aux['tangent']:
                out.polyline([frame.paper(p) for p in line], narrow, 'tangent', role)
            for line in aux['visible']:
                out.polyline([frame.paper(p) for p in line], wide, 'visible', role)
            out.text(((rect[0] + rect[2]) / 2, rect[1] - 9.0), f'VIEW {aux["letter"]}', 5.0, 'text', role + ':label', anchor='middle', bold=True)
            parent = frames.get(aux['plan']['parent'])
            if parent is not None:
                from mtstudio.kernel.drawing_aux import draw_view_arrow
                draw_view_arrow(out, parent, aux['normal'], aux['letter'], narrow, wide, arrowhead)
            drawn_auxiliary.append({'name': aux['letter'], 'parent': aux['plan']['parent'], 'rect': rect,
                                    'normal': tuple(round(c, 6) for c in aux['normal'])})
        for flat in flats:                   # each flat pattern, with its bend lines, where it was given room
            dfab.draw_flat(out, flat, section_rects[flat['letter']], float(scale_value), narrow, wide, f'view:{flat["letter"]}')
        for number, block in enumerate(table_blocks, 1):
            rect = section_rects[f'table:{number}']
            draw_table(out, number, block, rect[0], rect[1])
        extra_rows, extra_zones = [], []
        if bom_lines:                        # a balloon on the front view for every line of the bill of materials
            balloons, extra_zones, extra_rows = dfab.place_balloons(frames, parts, bom_lines, (fx0, fy0, fx1, fy1), keep_rect,
                                                                   [*section_rects.values(), *(r for k, r in placed.items() if (k != exploded_frame.id if exploded_frame else (frames.get(k) is None or frames[k].direction != 'front')))],
                                                 view=exploded_frame, moved=cache['exploded']['moved'] if exploded_frame else None, taken=hand_items)
            for role, centre, number, tail, pin in balloons:
                out.circle(centre, dfab.BALLOON_RADIUS, narrow * 2, 'balloon', role)
                out.text((centre[0], centre[1] - 1.3), str(number), 3.5, 'text', role, anchor='middle', bold=True)
                out.line(tail, pin, narrow, 'balloon', role)
                out.circle(pin, 0.6, narrow, 'balloon', role)
        for table in (sheet_tables if (bom_lines or flats) else ()):      # what the tables state counts in the redraw report
            if table.get('role'):
                extra_rows.append({'feature': table.get('feature', table['title']), 'quantity': table['title'].title(), 'status': 'note', 'view': None,
                                   'role': table['role'], 'detail': 'stated in the table on the sheet'})
        for flat in flats:
            extra_rows += [{'feature': f'flat pattern {flat["letter"]}', 'quantity': reason, 'status': 'unchecked', 'view': None, 'role': None,
                            'detail': 'not understood by the drawing engine yet'} for reason in flat['unchecked']]
        used = {c['letter'] for c in cuts} | {d['letter'] for d in hand_details} | {a['letter'] for a in hand_aux} | {a['letter'] for a in auxes}
        spare = [chr(c) for c in range(65, 91) if chr(c) not in used]
        from mtstudio.kernel import drawing_face_marks as face_marks
        if hand.get('placed'):
            from mtstudio.kernel.drawing_hand import place as place_by_hand
            by_hand = lambda annotator: place_by_hand(annotator, hand['placed'], compound, parts, bom_lines)
        else:
            by_hand = None
        redraw = annotate(out, extraction, frames, narrow, keep_rect, (fx0, fy0, fx1, fy1), letters=spare, details=bool(details),
                          manual_details=hand_details, auto_details=bool(details), ordinate=ordinate, references=resolved_references,
                          extra_rows=extra_rows + geometry_rows, extra_zones=extra_zones,
                          welds=dfab.weld_records(meshes) if hand.get('welds', True) else (), mates=mates if bom_lines else (),
                          marks=((), ()) if bom_lines else face_marks.of_part(meshes), inspection=bool(hand.get('inspection')), by_hand=by_hand, standard=standard, placed=hand.get('placed') or (),
                          general=(fields or {}).get('sheet.generalTolerance', 'ISO 2768-m'))      # a part's own drawing: an assembly sheet does not repeat them
        warnings.extend(redraw.pop('problems', []))
        warnings += [f'{row["name"]} ' + (f'has the tolerance {row["tolerance"]}' if row['tolerance'] else 'is marked for the drawing') + ', but no dimension on the sheet is that size. Add a view or a note for it.' for row in cache.get('not_placed', ())]
        redraw['sections'] = drawn_sections
        redraw['auxiliary'] = drawn_auxiliary
    else:   # overall sizes or none: the tables, flat patterns and balloons are still the drawing's content (they were drawn only with
            # automatic dimensions, so an assembly drawing with `dimensions overall` lost its bill of materials: RoadBike drawings)
        keep_rect = (fx1 - template['width'], fy0, fx1, fy0 + title_block_height(template) + (note_height + 2 if note_height else 0))
        for flat in flats:
            dfab.draw_flat(out, flat, section_rects[flat['letter']], float(scale_value), narrow, wide, f'view:{flat["letter"]}')
        for number, block in enumerate(table_blocks, 1):
            rect = section_rects[f'table:{number}']
            draw_table(out, number, block, rect[0], rect[1])
        if bom_lines:
            balloons, _, _ = dfab.place_balloons(frames, parts, bom_lines, (fx0, fy0, fx1, fy1), keep_rect,
                                                 [*section_rects.values(), *(r for k, r in placed.items() if (k != exploded_frame.id if exploded_frame else (frames.get(k) is None or frames[k].direction != 'front')))],
                                                 view=exploded_frame, moved=cache['exploded']['moved'] if exploded_frame else None, taken=hand_items)
            for role, centre, number, tail, pin in balloons:
                out.circle(centre, dfab.BALLOON_RADIUS, narrow * 2, 'balloon', role)
                out.text((centre[0], centre[1] - 1.3), str(number), 3.5, 'text', role, anchor='middle', bold=True)
                out.line(tail, pin, narrow, 'balloon', role)
                out.circle(pin, 0.6, narrow, 'balloon', role)
    if hand.get('placed') and redraw is None:      # overall sizes or none: what a person placed is drawn all the same
        from mtstudio.kernel.drawing_dimensions import Annotator
        from mtstudio.kernel.drawing_hand import place as place_by_hand
        placer = Annotator(out, frames, narrow, keep_rect, (fx0, fy0, fx1, fy1))
        from mtstudio.kernel.drawing_hand_holes import from_model
        placer.hand_holes = from_model(hand['placed'], frames, parts, toleranced)
        place_by_hand(placer, hand['placed'], compound, parts, bom_lines)
        warnings.extend(placer.problems)
    notes_rect = None
    if note_rows:
        base = fy0 + title_block_height(template) + 2
        notes_rect = (fx1 - template['width'], base, fx1, base + note_height)
    result = {'size': size, 'orientation': orientation, 'width': width, 'height': height, 'projection': projection,
            'scale': scale_value, 'scale_label': scale_label(scale_value), 'iso_scale': iso_scale,
            'views': placed, 'zones': (xs, ys), 'frame': (fx0, fy0, fx1, fy1),
            'title_block': (fx1 - template['width'], fy0, fx1, fy0 + title_block_height(template)), 'notes': notes_rect,
            'fields': values, 'items': out.items, 'line_group': (wide, narrow), 'warnings': warnings, 'title': name,
            'dimensions': mode, 'redraw': redraw, 'frames': frames, 'compound': compound}
    if redraw is not None:                 # what the automatic choices came to, for Bake (they become statements of the source)
        result['bake'] = {
            'size': size, 'scale': scale_label(scale_value), 'spacing': factor,
            'views': [{'id': s['id'], 'direction': s['direction'], 'scale': scale_label(iso_scale) if s['direction'] == 'iso' and iso_scale else None}
                      for s in specs if s['id'] in rects],
            'sections': [{'letter': d['name'][0], 'axis': d['axis'], 'value': d['value'], 'parent': d['parent']} for d in drawn_sections],
            'details': [{'letter': d['letter'], 'parent': d['parent'], 'centre': d['centre'], 'radius': d['radius'], 'ratio': d['ratio']}
                        for d in redraw.get('details', [])],
            'auxiliary': [{'letter': a['name'], 'parent': a['parent'], 'normal': a['normal']} for a in drawn_auxiliary],
            'broken': [{'axis': b['axis'], 'lo': b['lo'], 'hi': b['hi']} for b in (cache.get('broken_plans') or []) if view_breaks]}
    if mode == 'auto':        # readability: slide text off the lines it sits on, then measure the sheet (drawing_layout)
        from mtstudio.kernel.drawing_layout import check_layout, relocate_texts
        result['text_moved'] = relocate_texts(result)
        result['layout'] = check_layout(result)
        result['spacing'] = factor
        # more room between the views may clear what is left: try it, and keep the better sheet (lower layout score)
        if result['layout']['errors'] and factor < 1.7:
            try:
                retry = compose_sheet(compound, **{**asked, 'meshes': meshes}, spacing=round(factor * 1.35, 3), _cache=cache, _grow=_grow)
            except ValueError:                 # more room does not fit the sheet size or scale that was asked for: keep this one
                retry = None
            if retry and retry.get('layout') and retry['layout']['score'] < result['layout']['score']:
                result = retry
        # still not clean on a sheet size left on auto: try the next paper size up (only from the first call)
        papers = list(series)
        lost = lambda sheet: sum('no room on the sheet' in w for w in sheet.get('warnings', ()))      # details written in the source that found no space
        if _grow and asked['size'] == 'auto' and (result['layout']['errors'] or lost(result)) and result['size'] in papers[:-1]:
            bigger = compose_sheet(compound, **{**asked, 'meshes': meshes, 'size': papers[papers.index(result['size']) + 1]},
                                   spacing=None, _cache=cache, _grow=False)
            if bigger.get('layout') and (lost(bigger) < lost(result) or (lost(bigger) == lost(result) and bigger['layout']['score'] < result['layout']['score'])):
                bigger['grew'] = True
                result = bigger
    return result
