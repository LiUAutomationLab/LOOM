"""Decals: printed artwork on a face (a logo, a label, marketing text) that does not change the body.

A decal is a record on the solid (`decals`), not geometry: the body, its volume and its mass stay as they are, and the record travels with the part through
every operation and move. The 3D view draws it as a textured plate just above the face; the bill of materials lists it in the part's Decals property; the
Decal list export gives each decal's part, artwork, size and place for the print shop. The artwork is either text, written `text:SALE 20%`, or an
image kept in the model library (PNG, JPEG, WebP, GIF or SVG), written as its library path. Width and height are the printed size; a height of 0 keeps the
artwork's own proportions. Raised or cut logos are geometry: use Emboss or Engrave for those.

For a sticker lying over an edge or a curved face, or one the size of a whole face, keep the decal on a single flat face: the face nearest the point is used."""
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
    face, normal = _end_face(shape_of(solid), picked_point(raw['at']))
    start = _hole_start(face, normal, list(_point(raw['at'], 'at')))
    u, v, _ = plane_basis(list(normal))
    u = _rotate(list(u), list(normal), rotation)
    origin = [a + LIFT * n for a, n in zip(start, normal)]
    size = f'{width * 1000:g} x {height * 1000:g} mm' if height else f'{width * 1000:g} mm wide'
    name = ('text "' + source[5:] + '"') if source.startswith('text:') else Path(source).name
    entry = {'origin': origin, 'normal': list(normal), 'u': u, 'width': width, 'height': height, 'source': source, 'opacity': opacity, 'color': color,
             'label': f'{name}, {size}'}
    result = dict(solid)
    result['decals'] = [*(solid.get('decals') or []), entry]
    properties = dict(result.get('properties') or {})
    properties['Decals'] = '; '.join(filter(None, [properties.get('Decals'), entry['label']]))
    result['properties'] = properties
    return result


def moved(decals, trsf):
    """The decal records after the solid is moved by an Open CASCADE transformation."""
    from OCP.gp import gp_Pnt, gp_Vec

    def point(p):
        q = gp_Pnt(*p).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]

    def vector(v):
        q = gp_Vec(*v).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]
    return [{**d, 'origin': point(d['origin']), 'normal': vector(d['normal']), 'u': vector(d['u'])} for d in decals]


def decal_list(meshes):
    """CSV: every decal of the model with its part, artwork, printed size and place (millimetres), for the print shop."""
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'artwork', 'width_mm', 'height_mm', 'x_mm', 'y_mm', 'z_mm', 'face_normal', 'rotation_deg', 'opacity', 'color'])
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
            writer.writerow([part, entry['source'], f"{entry['width'] * 1000:.2f}", f"{entry['height'] * 1000:.2f}" if entry['height'] else 'auto',
                             *(f'{c * 1000:.2f}' for c in entry['origin']), ' '.join(f'{c:.3f}' for c in n), f'{angle:.1f}', f"{entry['opacity']:g}", entry['color']])
    if not found:
        raise ValueError('The model has no decals: add Production > Decal')
    return out.getvalue().encode('utf-8')
