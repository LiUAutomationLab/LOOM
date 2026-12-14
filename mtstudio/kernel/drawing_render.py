"""Writers for a composed drawing sheet (see `drawing_sheet`): SVG for the screen, PDF for printing.

Both read the same display list in paper millimetres (origin bottom-left, y up). The SVG is sized in
millimetres so it prints at scale; the PDF page is the trimmed sheet in points (1 mm = 72 / 25.4 pt).
Text uses Helvetica metrics in both: the PDF uses the standard Helvetica font (no embedding needed) and the
SVG asks for Arial/Helvetica, which share those widths, so centred and right-aligned text lines up the same.
"""
import math
import zlib
from html import escape

from mtstudio.kernel.drawing_sheet import dash_pattern

# Helvetica advance widths (Adobe AFM, 1/1000 em) for printable ASCII, plus the few WinAnsi signs drawings use.
_HELVETICA = dict(zip(
    ' !"#$%&\'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~',
    [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
     556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
     556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]))
_HELVETICA.update({'±': 584, '°': 400, 'Ø': 778, '×': 584, '…': 1000, 'µ': 556, '²': 333, '³': 333})
_HELVETICA_BOLD_FACTOR = 1.04


def helvetica_width(text, bold=False):
    """Width of `text` in em (multiply by the font size)."""
    width = sum(_HELVETICA.get(ch, 556) for ch in text) / 1000.0
    return width * (_HELVETICA_BOLD_FACTOR if bold else 1.0)


# ---------------------------------------------------------------- SVG
def render_svg(sheet):
    width, height = sheet['width'], sheet['height']
    fy = lambda y: height - y
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" height="{height:g}mm" viewBox="0 0 {width:g} {height:g}" '
           f'font-family="Arial, Helvetica, sans-serif" data-sheet="{sheet["size"]}" data-scale="{escape(sheet["scale_label"])}" '
           f'data-projection="{sheet["projection"]}">',
           f'<title>{escape(sheet["title"])} - {sheet["size"]} {sheet["scale_label"]}</title>',
           f'<rect width="{width:g}" height="{height:g}" fill="#ffffff"/>']
    narrow = sheet['line_group'][1]
    layer = None
    for item in sheet['items']:
        if item['layer'] != layer:
            if layer is not None:
                out.append('</g>')
            layer = item['layer']
            out.append(f'<g data-layer="{layer}">')
        role = f' data-role="{escape(item["role"])}"' if item.get('role') else ''
        kind = item['kind']
        if kind == 'polyline':
            pts = ' '.join(f'{x:.3f},{fy(y):.3f}' for x, y in item['points'])
            dash = dash_pattern(item.get('line_type'), narrow)
            dash_attr = f' stroke-dasharray="{" ".join(f"{d:g}" for d in dash)}"' if dash else ''
            tag = 'polygon' if item.get('closed') else 'polyline'
            out.append(f'<{tag} points="{pts}" fill="none" stroke="#000" stroke-width="{item["width"]:g}" '
                       f'stroke-linecap="round" stroke-linejoin="round"{dash_attr}{role}/>')
        elif kind == 'circle':
            cx, cy = item['centre']
            dash = dash_pattern(item.get('line_type'), narrow)
            dash_attr = f' stroke-dasharray="{" ".join(f"{d:g}" for d in dash)}"' if dash else ''
            out.append(f'<circle cx="{cx:.3f}" cy="{fy(cy):.3f}" r="{item["radius"]:.3f}" fill="none" stroke="#000" '
                       f'stroke-width="{item["width"]:g}"{dash_attr}{role}/>')
        elif kind == 'polygon':
            pts = ' '.join(f'{x:.3f},{fy(y):.3f}' for x, y in item['points'])
            out.append(f'<polygon points="{pts}" fill="#000" stroke="none"{role}/>')
        elif kind == 'text':
            x, y = item['position']
            anchor = {'start': 'start', 'middle': 'middle', 'end': 'end'}[item['anchor']]
            weight = ' font-weight="bold"' if item.get('bold') else ''
            rotate = f' transform="rotate({-item["rotate"]:g} {x:.3f} {fy(y):.3f})"' if item.get('rotate') else ''
            out.append(f'<text x="{x:.3f}" y="{fy(y):.3f}" font-size="{item["size"] / 0.716:.3f}" text-anchor="{anchor}"{weight}{rotate}{role}>'
                       f'{escape(item["text"])}</text>')
    if layer is not None:
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out).encode('utf-8')


# A drawing's text height is the height of capital letters (ISO 3098); Helvetica capitals are 0.716 em tall,
# so the font size is the cap height / 0.716.
CAP_HEIGHT = 0.716


# ---------------------------------------------------------------- PDF
PT = 72.0 / 25.4


def _num(value):
    text = f'{value:.3f}'.rstrip('0').rstrip('.')
    return text if text not in ('-0', '') else '0'


def _pdf_string(text):
    data = text.encode('cp1252', errors='replace')
    return '(' + ''.join(chr(b) if 32 <= b < 127 and chr(b) not in '()\\' else f'\\{b:03o}' for b in data) + ')'


def _circle_path(cx, cy, r):
    k = 0.5522847498 * r
    return (f'{_num(cx + r)} {_num(cy)} m '
            f'{_num(cx + r)} {_num(cy + k)} {_num(cx + k)} {_num(cy + r)} {_num(cx)} {_num(cy + r)} c '
            f'{_num(cx - k)} {_num(cy + r)} {_num(cx - r)} {_num(cy + k)} {_num(cx - r)} {_num(cy)} c '
            f'{_num(cx - r)} {_num(cy - k)} {_num(cx - k)} {_num(cy - r)} {_num(cx)} {_num(cy - r)} c '
            f'{_num(cx + k)} {_num(cy - r)} {_num(cx + r)} {_num(cy - k)} {_num(cx + r)} {_num(cy)} c h')


def render_pdf(sheet):
    """A one-page PDF 1.4 of the sheet, drawn in millimetres (the content stream scales mm to points)."""
    narrow = sheet['line_group'][1]
    ops = [f'{_num(PT)} 0 0 {_num(PT)} 0 0 cm', '1 J 1 j 0 G 0 g']
    current = {}

    def stroke_state(width, line_type):
        dash = dash_pattern(line_type, narrow)
        state = (width, tuple(dash or ()))
        if current.get('stroke') != state:
            ops.append(f'{_num(width)} w [{" ".join(_num(d) for d in dash or [])}] 0 d')
            current['stroke'] = state

    for item in sheet['items']:
        kind = item['kind']
        if kind == 'polyline':
            pts = item['points']
            if len(pts) < 2:
                continue
            stroke_state(item['width'], item.get('line_type'))
            path = f'{_num(pts[0][0])} {_num(pts[0][1])} m ' + ' '.join(f'{_num(x)} {_num(y)} l' for x, y in pts[1:])
            ops.append(path + (' s' if item.get('closed') else ' S'))
        elif kind == 'circle':
            stroke_state(item['width'], item.get('line_type'))
            ops.append(_circle_path(*item['centre'], item['radius']) + ' S')
        elif kind == 'polygon':
            pts = item['points']
            ops.append(f'{_num(pts[0][0])} {_num(pts[0][1])} m ' + ' '.join(f'{_num(x)} {_num(y)} l' for x, y in pts[1:]) + ' h f')
        elif kind == 'text':
            size = item['size'] / CAP_HEIGHT
            bold = bool(item.get('bold'))
            width = helvetica_width(item['text'], bold) * size
            shift = {'start': 0.0, 'middle': -width / 2, 'end': -width}[item['anchor']]
            x, y = item['position']
            a = math.radians(item.get('rotate') or 0.0)
            ca, sa = math.cos(a), math.sin(a)
            tx, ty = x + shift * ca, y + shift * sa
            ops.append(f'BT /{"F2" if bold else "F1"} {_num(size)} Tf {_num(ca)} {_num(sa)} {_num(-sa)} {_num(ca)} {_num(tx)} {_num(ty)} Tm '
                       f'{_pdf_string(item["text"])} Tj ET')
    content = zlib.compress('\n'.join(ops).encode('latin-1'))
    width_pt, height_pt = sheet['width'] * PT, sheet['height'] * PT
    title = _pdf_string(f'{sheet["title"]} - {sheet["size"]} {sheet["scale_label"]}')
    objects = [
        '<< /Type /Catalog /Pages 2 0 R >>',
        '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_num(width_pt)} {_num(height_pt)}] /Contents 4 0 R '
        '/Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>',
        None,   # the content stream, written below
        '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
        '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>',
        f'<< /Title {title} /Producer (MT Studio drawing sheet) >>',
    ]
    pdf = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        if body is None:
            pdf += f'{number} 0 obj\n<< /Length {len(content)} /Filter /FlateDecode >>\nstream\n'.encode('latin-1') + content + b'\nendstream\nendobj\n'
        else:
            pdf += f'{number} 0 obj\n{body}\nendobj\n'.encode('latin-1')
    xref = len(pdf)
    pdf += f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode('latin-1')
    for offset in offsets:
        pdf += f'{offset:010d} 00000 n \n'.encode('latin-1')
    pdf += f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {len(objects)} 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode('latin-1')
    return bytes(pdf)


# ---------------------------------------------------------------- DXF
_DXF_SYMBOLS = {'Ø': '%%c', '°': '%%d', '±': '%%p', '×': 'x', '…': '...', 'µ': 'u', '²': '2', '³': '3'}
_DXF_TYPES = {'dashed': 'DASHED', 'chain': 'CHAIN', 'phantom': 'PHANTOM'}


def _dxf_text(text):
    return ''.join(_DXF_SYMBOLS.get(ch, ch if 32 <= ord(ch) < 127 else '?') for ch in str(text))


def render_dxf(sheet):
    """The sheet as an AutoCAD R12 ASCII DXF in millimetres (opens in every CAD system and in laser and CNC software):
    one layer per drawing layer (VISIBLE, HIDDEN, DIMENSION, ...), lines, circles, filled arrowheads as SOLIDs and text. Line types are
    the ISO 128-20 ones, sized from the sheet's narrow line width."""
    narrow = sheet['line_group'][1]
    out = []

    def pair(code, value):
        out.append(f'{code}')
        out.append(f'{value}')

    def point(codes, x, y):
        pair(codes[0], f'{x:.4f}')
        pair(codes[1], f'{y:.4f}')
        pair(codes[2], '0.0')
    layers = []
    for item in sheet['items']:
        name = item['layer'].upper()
        if name not in layers:
            layers.append(name)
    pair(0, 'SECTION'); pair(2, 'HEADER')
    pair(9, '$ACADVER'); pair(1, 'AC1009')
    pair(9, '$EXTMIN'); point((10, 20, 30), 0, 0)
    pair(9, '$EXTMAX'); point((10, 20, 30), sheet['width'], sheet['height'])
    pair(0, 'ENDSEC')
    pair(0, 'SECTION'); pair(2, 'TABLES')
    pair(0, 'TABLE'); pair(2, 'LTYPE'); pair(70, len(_DXF_TYPES) + 1)
    pair(0, 'LTYPE'); pair(2, 'CONTINUOUS'); pair(70, 0); pair(3, 'Solid line'); pair(72, 65); pair(73, 0); pair(40, '0.0')
    for kind, name in _DXF_TYPES.items():
        pattern = dash_pattern(kind, narrow)
        pair(0, 'LTYPE'); pair(2, name); pair(70, 0); pair(3, kind); pair(72, 65); pair(73, len(pattern))
        pair(40, f'{sum(pattern):.4f}')
        for k, length in enumerate(pattern):
            pair(49, f'{length if k % 2 == 0 else -length:.4f}')       # dashes are positive, gaps negative
    pair(0, 'ENDTAB')
    pair(0, 'TABLE'); pair(2, 'LAYER'); pair(70, len(layers))
    for number, name in enumerate(layers, 1):
        pair(0, 'LAYER'); pair(2, name); pair(70, 0); pair(62, 7); pair(6, 'CONTINUOUS')
    pair(0, 'ENDTAB')
    pair(0, 'ENDSEC')
    pair(0, 'SECTION'); pair(2, 'ENTITIES')
    for item in sheet['items']:
        layer = item['layer'].upper()
        kind = item['kind']
        line_type = _DXF_TYPES.get(item.get('line_type'), 'CONTINUOUS')
        if kind == 'polyline':
            points = list(item['points'])
            if item.get('closed') and points:
                points.append(points[0])
            for a, b in zip(points, points[1:]):
                pair(0, 'LINE'); pair(8, layer); pair(6, line_type)
                point((10, 20, 30), *a)
                point((11, 21, 31), *b)
        elif kind == 'circle':
            pair(0, 'CIRCLE'); pair(8, layer); pair(6, line_type)
            point((10, 20, 30), *item['centre'])
            pair(40, f'{item["radius"]:.4f}')
        elif kind == 'polygon':
            pts = list(item['points'])
            if len(pts) < 3:
                continue
            pts = pts[:3] + [pts[2]] if len(pts) == 3 else pts[:2] + [pts[3], pts[2]]    # SOLID's corner order is 1, 2, 4, 3
            pair(0, 'SOLID'); pair(8, layer)
            for codes, p in zip(((10, 20, 30), (11, 21, 31), (12, 22, 32), (13, 23, 33)), pts):
                point(codes, *p)
        elif kind == 'text':
            x, y = item['position']
            # centred and right-aligned text is written left-aligned from a start point worked out here: not every program that reads
            # DXF honours the alignment fields, and every one honours a start point
            width = helvetica_width(item['text'], bool(item.get('bold'))) * item['size'] / CAP_HEIGHT
            back = {'start': 0.0, 'middle': width / 2, 'end': width}[item['anchor']]
            turn = math.radians(item.get('rotate') or 0.0)
            pair(0, 'TEXT'); pair(8, layer)
            point((10, 20, 30), x - back * math.cos(turn), y - back * math.sin(turn))
            pair(40, f'{item["size"]:.4f}')
            pair(1, _dxf_text(item['text']))
            if item.get('rotate'):
                pair(50, f'{item["rotate"]:.3f}')
    pair(0, 'ENDSEC')
    pair(0, 'EOF')
    return ('\r\n'.join(out) + '\r\n').encode('ascii')
