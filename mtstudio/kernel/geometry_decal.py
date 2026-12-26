"""Decals: printed artwork on a face (a logo, a label, marketing text) that does not change the body.

A decal is a record on the solid (`decals`), not geometry: the body, its volume and its mass stay as they are, and the record travels with the part through
every operation and move. The 3D view draws it as a textured plate just above the face; the bill of materials lists it in the part's Decals property; the
Decal list export gives each decal's part, artwork, size and place for the print shop. The artwork is either text, written `text:SALE 20%`, or an
image kept in the model library (PNG, JPEG, WebP, GIF or SVG), written as its library path. Width and height are the printed size; a height of 0 keeps the
artwork's own proportions. Raised or cut logos are geometry: use Emboss or Engrave for those.

The decal lies on the face nearest the point. On a cylinder or a cone it wraps round the axis (the record's `wrap`): the 3D view bends the plate, and
the decal list gives the wrap angle; a flat sticker wraps a cylinder without stretching. On a doubly curved face (a sphere, a freeform surface) a flat
sticker must stretch: the list gives the stretch from the face's curvature, and above about 3 % names a method that prints on the curve (pad print,
in-mould labelling, water transfer) instead (Production audit PRD-038)."""
from __future__ import annotations

import math
from pathlib import Path

IMAGE_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml'}
LIFT = 0.00005   # metres: the plate stands this far off the face so it never sinks into it


def asset_file(relative):
    """Resolve a library-relative image path; absolute paths and paths climbing out of the library are refused."""
    from mtstudio.kernel.geometry_kernel import STEP_ROOT
    text = str(relative).strip().replace(chr(92), '/')
    if not text or text.startswith('/') or ':' in text or '..' in Path(text).parts:
        raise ValueError('The artwork must be text:... or an image path relative to the model library, for example "User Library/Brand/logo.svg"')
    path = (STEP_ROOT / text).resolve()
    if STEP_ROOT.resolve() not in path.parents:
        raise ValueError('The artwork must stay inside the model library')
    if path.suffix.lower() not in IMAGE_TYPES:
        raise ValueError(f"Artwork images can be {', '.join(sorted(IMAGE_TYPES))}")
    if not path.is_file():
        raise ValueError(f'Artwork image not found in the model library: {text}')
    return path


def _rotate(vector, axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    k = axis
    dot = sum(a * b for a, b in zip(vector, k))
    cross = [k[1] * vector[2] - k[2] * vector[1], k[2] * vector[0] - k[0] * vector[2], k[0] * vector[1] - k[1] * vector[0]]
    return [vector[i] * c + cross[i] * s + k[i] * dot * (1 - c) for i in range(3)]


def decal(raw):
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_hardware import _hole_start
    from mtstudio.kernel.geometry_kernel import _num, _point, picked_point, shape_of
    from mtstudio.kernel.sketch import plane_basis
    solid = raw['solid']
    source = str(raw.get('artwork') or '').strip()
    if source.lower().startswith('text:'):
        label_text = source[5:].strip()
        if not label_text:
            raise ValueError('A text decal needs its words after "text:", for example text:SALE 20%')
        source = 'text:' + label_text
    else:
        asset_file(source)
    width = _num(raw['width'], 'width', positive=True)
    height = _num(raw.get('height', 0.0), 'height', nonnegative=True)
    rotation = _num(raw.get('rotation', 0.0), 'rotation')
    opacity = _num(raw.get('opacity', 1.0), 'opacity', nonnegative=True)
    if opacity > 1:
        raise ValueError('opacity is 0 (invisible) to 1 (solid)')
    color = str(raw.get('color') or '#111111').strip()
    if len(color) != 7 or not color.startswith('#') or any(c not in '0123456789abcdefABCDEF' for c in color[1:]):
        raise ValueError('color must look like #ff6600')
    at = picked_point(raw['at'])
    curved = curved_face_at(shape_of(solid), at, list(_point(raw['at'], 'at')))
    if curved:
        face, normal, start = curved
    else:
        face, normal = _end_face(shape_of(solid), at)
        start = _hole_start(face, normal, list(_point(raw['at'], 'at')))
    u, v, _ = plane_basis(list(normal))
    u = _rotate(list(u), list(normal), rotation)
    origin = [a + LIFT * n for a, n in zip(start, normal)]
    size = f'{width * 1000:g} x {height * 1000:g} mm' if height else f'{width * 1000:g} mm wide'
    name = ('text "' + source[5:] + '"') if source.startswith('text:') else Path(source).name
    entry = {'origin': origin, 'normal': list(normal), 'u': u, 'width': width, 'height': height, 'source': source, 'opacity': opacity, 'color': color,
             'label': f'{name}, {size}'}
    wrap = face_wrap(face, start)
    if wrap:
        entry['wrap'] = wrap
    result = dict(solid)
    result['decals'] = [*(solid.get('decals') or []), entry]
    properties = dict(result.get('properties') or {})
    properties['Decals'] = '; '.join(filter(None, [properties.get('Decals'), entry['label']]))
    result['properties'] = properties
    return result


def curved_face_at(shape, at, point):
    """(face, outward normal, the point on it) when the face nearest the point is curved, else None (a flat face: _end_face finds it)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_shapes, _unique_faces
    faces = _unique_faces(shape)
    try:
        face = _nearest_shapes(shape, faces, [at], 'face')[0]
    except ValueError:
        return None
    if _face_normal(face) is not None:
        return None
    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    if not projection.NbPoints():
        return None
    u, v = projection.LowerDistanceParameters()
    adaptor = BRepAdaptor_Surface(face)
    props = BRepLProp_SLProps(adaptor, u, v, 1, 1e-7)
    if props.IsNormalDefined():
        n = props.Normal()
    else:      # a pole: the normal points from the surface's centre, or the outward face normal of a tiny step in
        q = projection.NearestPoint()
        from OCP.GeomAbs import GeomAbs_Sphere
        if adaptor.GetType() != GeomAbs_Sphere:
            return None
        c = adaptor.Sphere().Location()
        d = [q.X() - c.X(), q.Y() - c.Y(), q.Z() - c.Z()]
        length = math.sqrt(sum(x * x for x in d)) or 1.0
        from OCP.gp import gp_Dir
        n = gp_Dir(*[x / length for x in d])
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    normal = [sign * n.X(), sign * n.Y(), sign * n.Z()]
    q = projection.NearestPoint()
    return face, normal, [q.X(), q.Y(), q.Z()]


def face_wrap(face, point):
    """How a decal at `point` (metres) lies on `face`: None on a plane; {'kind': 'cylinder', 'axis_point', 'axis', 'radius'} on a cylinder (a cone
    is taken as the cylinder of its radius there); {'kind': 'double', 'radii': [r1, r2]} on a doubly curved face (its principal radii, metres)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind == GeomAbs_Plane:
        return None
    if kind == GeomAbs_Sphere:
        radius = surface.Sphere().Radius()
        return {'kind': 'double', 'radii': [radius, radius]}
    if kind in (GeomAbs_Cylinder, GeomAbs_Cone):
        axis = (surface.Cylinder() if kind == GeomAbs_Cylinder else surface.Cone()).Axis()
        p, d = axis.Location(), axis.Direction()
        a = [d.X(), d.Y(), d.Z()]
        rel = [point[i] - c for i, c in enumerate((p.X(), p.Y(), p.Z()))]
        along = sum(x * y for x, y in zip(rel, a))
        radius = math.sqrt(max(sum(x * x for x in rel) - along * along, 0.0))
        return {'kind': 'cylinder', 'axis_point': [p.X(), p.Y(), p.Z()], 'axis': a, 'radius': radius}
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.BRep import BRep_Tool
    from OCP.gp import gp_Pnt
    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    if not projection.NbPoints():
        return None
    u, v = projection.LowerDistanceParameters()
    props = BRepLProp_SLProps(surface, u, v, 2, 1e-7)
    if not props.IsCurvatureDefined():      # a pole or a seam: a step into the face
        du = (surface.LastUParameter() - surface.FirstUParameter()) * 1e-3
        dv = (surface.LastVParameter() - surface.FirstVParameter()) * 1e-3
        props = BRepLProp_SLProps(surface, u + du, v + dv, 2, 1e-7)
        if not props.IsCurvatureDefined():
            return None
    k1, k2 = abs(props.MaxCurvature()), abs(props.MinCurvature())
    if k1 < 1e-9 and k2 < 1e-9:
        return None
    if k2 < 1e-9:      # curved one way only (a developable freeform): wraps like a cylinder of that radius, no stretch
        return {'kind': 'bent', 'radius': 1 / k1}
    return {'kind': 'double', 'radii': [1 / k1, 1 / k2]}


def wrap_figures(entry, height):
    """(wrap angle in degrees or None, stretch in % or None, a note) of a decal of `height` metres (None: unknown) on its curved face."""
    wrap = entry.get('wrap')
    if not wrap:
        return None, None, ''
    if wrap['kind'] in ('cylinder', 'bent'):
        r = wrap['radius']
        a, axis_point = wrap.get('axis'), wrap.get('axis_point')
        across = entry['width']
        if a:      # the decal's extent round the axis: its width along u less the part of u along the axis, and the same for its height along v
            n, u = entry['normal'], entry['u']
            v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
            ua, va = abs(sum(x * y for x, y in zip(u, a))), abs(sum(x * y for x, y in zip(v, a)))
            across = entry['width'] * math.sqrt(max(0.0, 1 - ua * ua)) + (height or 0.0) * math.sqrt(max(0.0, 1 - va * va))
        angle = math.degrees(across / r) if r > 0 else None
        note = 'wraps without stretching' + (': it goes more than once round and overlaps itself' if angle and angle > 360 else '')
        return angle, 0.0, note
    r1, r2 = wrap['radii']
    half = math.hypot(entry['width'], height or entry['width']) / 2
    stretch = 100 * half * half / (6 * r1 * r2)      # a flat patch on a surface of Gaussian curvature 1/(r1 r2): its rim stretches about K a^2 / 6
    note = ('a flat sticker can follow it' if stretch < 1 else 'a soft vinyl sticker, applied warm' if stretch < 3
            else 'too curved for a flat sticker: pad print, water transfer or an in-mould label')
    return None, stretch, note


def moved(decals, trsf):
    """The decal records after the solid is moved by an Open CASCADE transformation."""
    from OCP.gp import gp_Pnt, gp_Vec

    def point(p):
        q = gp_Pnt(*p).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]

    def vector(v):
        q = gp_Vec(*v).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]
    def wrap(w):
        if not w or 'axis' not in w:
            return w
        return {**w, 'axis_point': point(w['axis_point']), 'axis': vector(w['axis'])}
    return [{**d, 'origin': point(d['origin']), 'normal': vector(d['normal']), 'u': vector(d['u']), **({'wrap': wrap(d['wrap'])} if d.get('wrap') else {})}
            for d in decals]


def artwork_aspect(source):
    """Width over height of a decal's artwork, as the 3D view draws it (ui/src/decals.js): text in bold Arial on a 256 px high strip, or the image's own
    size (PNG, JPEG, GIF, WebP header or an SVG's viewBox / width and height). None when it cannot be read."""
    import re
    import struct
    text = str(source or '')
    if text.startswith('text:'):
        words = text[5:]
        return max(256.0, len(words) * 0.6 * 0.7 * 256 + 0.3 * 256) / 256   # Arial bold: about 0.6 of the font size per letter
    try:
        path = asset_file(text)
        data = path.read_bytes()[:400000]
    except (ValueError, OSError):
        return None
    try:
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            width, height = struct.unpack('>II', data[16:24])
        elif data[:6] in (b'GIF87a', b'GIF89a'):
            width, height = struct.unpack('<HH', data[6:10])
        elif data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            chunk = data[12:16]
            if chunk == b'VP8X':
                width, height = 1 + int.from_bytes(data[24:27], 'little'), 1 + int.from_bytes(data[27:30], 'little')
            elif chunk == b'VP8L':
                bits = int.from_bytes(data[21:25], 'little')
                width, height = 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
            else:
                width, height = struct.unpack('<HH', data[26:30])
                width, height = width & 0x3FFF, height & 0x3FFF
        elif data[:2] == b'\xff\xd8':
            at = 2
            while at < len(data) - 9:
                marker, size = data[at + 1], struct.unpack('>H', data[at + 2:at + 4])[0]
                if marker in (0xC0, 0xC1, 0xC2):
                    height, width = struct.unpack('>HH', data[at + 5:at + 9])
                    break
                at += 2 + size
            else:
                return None
        else:
            head = data.decode('utf-8', 'ignore')
            box = re.search(r'viewBox\s*=\s*["\']\s*[-0-9.e]+[ ,]+[-0-9.e]+[ ,]+([0-9.e]+)[ ,]+([0-9.e]+)', head)
            if box:
                width, height = float(box.group(1)), float(box.group(2))
            else:
                w, h = re.search(r'<svg[^>]*\swidth\s*=\s*["\']([0-9.]+)', head), re.search(r'<svg[^>]*\sheight\s*=\s*["\']([0-9.]+)', head)
                if not (w and h):
                    return None
                width, height = float(w.group(1)), float(h.group(1))
        return width / height if width and height else None
    except (struct.error, ValueError, IndexError):
        return None


def artwork_colours(source):
    """How many colours the artwork prints with: 1 for text, the distinct fills and strokes of an SVG, None for a photo (full colour)."""
    import re
    text = str(source or '')
    if text.startswith('text:'):
        return 1
    try:
        path = asset_file(text)
    except ValueError:
        return None
    if path.suffix.lower() != '.svg':
        return None
    found = {c.lower() for c in re.findall(r'(?:fill|stroke)\s*[:=]\s*["\']?\s*(#[0-9a-fA-F]{3,8}|[a-zA-Z]+)', path.read_text(encoding='utf-8', errors='ignore'))}
    return len(found - {'none', 'transparent', 'currentcolor'}) or 1


def print_method(source):
    """(colours, method): a suggestion for the print shop, from the number of colours: few spot colours print well by screen or pad printing, a
    photo or many colours by digital (inkjet) printing or a printed label."""
    colours = artwork_colours(source)
    if colours is None:
        return 'full colour', 'digital print or printed label'
    return str(colours), 'screen or pad print (spot colours)' if colours <= 3 else 'digital print or printed label'


def decal_sheet(meshes):
    """SVG at print size (1 SVG unit = 1 mm): every decal's artwork drawn at its printed width and height, one under the other, with its part, size
    and print method, for the print shop to print or cut from (audit PRD-038)."""
    import base64
    from xml.sax.saxutils import escape
    items, y, width = [], 10.0, 60.0
    for index, mesh in enumerate(meshes):
        for entry in mesh.get('decals') or []:
            if entry.get('reference'):
                continue
            w = entry['width'] * 1000
            h = entry['height'] * 1000 if entry['height'] else w / (artwork_aspect(entry['source']) or 1.0)
            part = str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')
            colours, method = _method(entry, h / 1000)
            angle, stretch, note = wrap_figures(entry, h / 1000)
            wrapped = f' · wraps {angle:.0f}° round a cylinder' if angle is not None else f' · stretches {stretch:.1f} %: {note}' if stretch else ''
            label = escape(f"{part} · {w:.1f} x {h:.1f} mm · {colours} colour(s) · {method}{wrapped}")
            if entry['source'].startswith('text:'):
                art = (f'<text x="{10 + w / 2:.2f}" y="{y + h * 0.75:.2f}" font-family="Arial, Helvetica, sans-serif" font-weight="bold" font-size="{h * 0.7:.2f}" '
                       f'text-anchor="middle" textLength="{w * 0.88:.2f}" lengthAdjust="spacingAndGlyphs" fill="{escape(entry["color"])}">{escape(entry["source"][5:])}</text>')
            else:
                try:
                    path = asset_file(entry['source'])
                    data = base64.b64encode(path.read_bytes()).decode('ascii')
                    art = f'<image x="10" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" preserveAspectRatio="none" href="data:{IMAGE_TYPES[path.suffix.lower()]};base64,{data}"/>'
                except (ValueError, OSError):
                    art = f'<text x="10" y="{y + 5:.2f}" font-size="4">artwork not found: {escape(entry["source"])}</text>'
            items.append(f'<rect x="10" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="#999" stroke-width="0.1" stroke-dasharray="1 1"/>{art}'
                         f'<text x="10" y="{y + h + 5:.2f}" font-family="Arial, Helvetica, sans-serif" font-size="3" fill="#333">{label}</text>')
            y += h + 15
            width = max(width, w + 20, len(label) * 1.6 + 20)
    if not items:
        raise ValueError('The model has no decals: add Production > Decal')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.1f}mm" height="{y:.1f}mm" viewBox="0 0 {width:.1f} {y:.1f}">'
            + ''.join(items) + '</svg>').encode('utf-8')


def _method(entry, height):
    """(colours, method): the artwork's, unless the face is too curved for a flat print, then pad printing or water transfer."""
    colours, method = print_method(entry['source'])
    _, stretch, _ = wrap_figures(entry, height)
    if stretch is not None and stretch >= 3:
        method = 'pad print or water transfer (curved face)'
    return colours, method


def _wrap_cells(entry, height):
    angle, stretch, note = wrap_figures(entry, height)
    face = {'cylinder': 'cylinder', 'bent': 'curved one way', 'double': 'doubly curved'}.get((entry.get('wrap') or {}).get('kind'), 'flat')
    return [face, f'{angle:.1f}' if angle is not None else '', f'{stretch:.2f}' if stretch is not None else '', note]


def decal_list(meshes):
    """CSV: every decal of the model with its part, artwork, printed size and place (millimetres), for the print shop."""
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'artwork', 'width_mm', 'height_mm', 'x_mm', 'y_mm', 'z_mm', 'face_normal', 'rotation_deg', 'opacity', 'color', 'colours', 'method',
                     'face', 'wrap_deg', 'stretch_percent', 'wrap_note'])
    found = False
    for index, mesh in enumerate(meshes):
        for entry in mesh.get('decals') or []:
            if entry.get('reference'):      # a canvas to model over (P15): drawn on the face, never printed
                continue
            found = True
            part = str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')
            n, u = entry['normal'], entry['u']
            # the angle of the decal's width direction from the face's reference axis (the in-plane axis plane_basis gives)
            from mtstudio.kernel.sketch import plane_basis
            ref = plane_basis(list(n))[0]
            cross = [ref[1] * u[2] - ref[2] * u[1], ref[2] * u[0] - ref[0] * u[2], ref[0] * u[1] - ref[1] * u[0]]
            angle = math.degrees(math.atan2(sum(a * b for a, b in zip(cross, n)), sum(a * b for a, b in zip(ref, u))))
            height = entry['height']
            if not height:   # "auto": the artwork's own proportion, as the 3D view prints it; the print shop needs the size (audit PRD-037)
                aspect = artwork_aspect(entry['source'])
                height = entry['width'] / aspect if aspect else None
            writer.writerow([part, entry['source'], f"{entry['width'] * 1000:.2f}", f"{height * 1000:.2f}" if height else 'auto',
                             *(f'{c * 1000:.2f}' for c in entry['origin']), ' '.join(f'{c:.3f}' for c in n), f'{angle:.1f}', f"{entry['opacity']:g}", entry['color'],
                             *_method(entry, height), *_wrap_cells(entry, height)])
    if not found:
        raise ValueError('The model has no decals: add Production > Decal')
    return out.getvalue().encode('utf-8')
