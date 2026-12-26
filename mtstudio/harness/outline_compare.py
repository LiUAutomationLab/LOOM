"""The model's outline laid over a photo or drawing of the thing, seen from the same side: where the two differ and by how much.

view_look gave an agent a picture of its model, and the agent compared it with the photo by eye; nothing measured the outline, and a mouse
came out a third too tall without a word (surfacing audit, agents 11). Here both become silhouettes on one millimetre grid:

    model    every triangle of the built bodies projected square onto the side's plane (no perspective);
    picture  what differs from the picture's background (read from its border), with closed outlines filled, so a line drawing counts;
             the largest such shape is the object.

The picture is scaled so the object is size_mm across (its width on the picture), or, without size_mm, as wide as the model: then only the
shape is compared, not the size. The two are centred on each other. The answer: how far the model's outline lies outside the picture's and
inside it at worst, and where (in mm, along the view's right and up), the share of the two shapes that do not overlap, the heights, and a
picture with the model's outline drawn over the photo, the model's extra in red and what it lacks in blue.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

GRID = 500      # cells across the larger of the two shapes


def _model_mask(scene: dict, side: str, cell: float):
    """The model's silhouette from `side` on a grid of `cell` metres: (mask, the grid's origin in (right, up) metres)."""
    import numpy as np
    from PIL import Image, ImageDraw
    from mtstudio.harness.snapshot import VIEWS
    direction, up = (np.asarray(v, dtype=float) for v in VIEWS[side])
    forward = direction / np.linalg.norm(direction)
    right = np.cross(up, forward)
    right /= np.linalg.norm(right)
    upward = np.cross(forward, right)
    flat = []
    for mesh in scene['bodies']:
        try:
            points = np.asarray(mesh['vertices'], dtype=float).reshape(-1, 3)
            faces = np.asarray(mesh['triangles'], dtype=np.int64).reshape(-1, 3)
        except (KeyError, ValueError, TypeError):
            continue
        if len(points) and len(faces):
            flat.append(np.stack([points @ right, points @ upward], axis=-1)[faces])
    if not flat:
        raise ValueError('The model has no body to draw an outline of.')
    triangles = np.concatenate(flat)
    low = triangles.reshape(-1, 2).min(axis=0)
    high = triangles.reshape(-1, 2).max(axis=0)
    size = np.ceil((high - low) / cell).astype(int) + 3
    image = Image.new('1', (int(size[0]), int(size[1])), 0)
    pen = ImageDraw.Draw(image)
    cells = (triangles - low) / cell + 1
    for tri in cells:
        pen.polygon([(float(u), float(size[1] - 1 - v)) for u, v in tri], fill=1, outline=1)
    return np.asarray(image, dtype=bool), low - cell, (right, upward)


def picture_mask(data: bytes):
    """The object's silhouette on the picture: pixels that differ from the background (read from the border), outlines filled, the largest
    shape kept. (mask, the picture in grey)."""
    import numpy as np
    from PIL import Image, ImageOps
    from scipy import ndimage
    picture = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
    scale = 900 / max(picture.size)
    if scale < 1:
        picture = picture.resize((max(1, round(picture.width * scale)), max(1, round(picture.height * scale))), Image.LANCZOS)
    pixels = np.asarray(picture, dtype=float)
    border = np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])
    background = np.median(border, axis=0)
    away = np.linalg.norm(pixels - background, axis=2)
    spread = np.linalg.norm(border - background, axis=1)
    cut = max(float(np.percentile(spread, 95)) * 2.0, 40.0)      # well past the background's own noise
    mask = away > cut
    mask = ndimage.binary_closing(mask, iterations=2)
    mask = ndimage.binary_fill_holes(mask)
    labels, count = ndimage.label(mask)
    if not count:
        raise ValueError('Nothing on the picture stands out from its background: use a photo against a plain background, or a drawing.')
    sizes = ndimage.sum(mask, labels, range(1, count + 1))
    mask = labels == (int(np.argmax(sizes)) + 1)
    return mask, np.asarray(picture.convert('L'))


def _crop(mask):
    import numpy as np
    rows, cols = np.any(mask, axis=1), np.any(mask, axis=0)
    r0, r1 = np.where(rows)[0][[0, -1]]
    c0, c1 = np.where(cols)[0][[0, -1]]
    return mask[r0:r1 + 1, c0:c1 + 1], (r0, r1, c0, c1)


def compare(scene: dict, side: str, data: bytes, size_mm: float | None = None) -> dict:
    """The comparison (see the module docstring): numbers, findings and the overlay picture as base64 PNG."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    flat = [np.asarray(m['vertices'], dtype=float).reshape(-1, 3) for m in scene['bodies'] if m.get('vertices')]
    if not flat:
        raise ValueError('The model has no body to draw an outline of.')
    every = np.concatenate(flat)
    extent = float(np.ptp(every, axis=0).max()) or 1e-3
    cell = extent / GRID
    model, _, _ = _model_mask(scene, side, cell)
    model, _ = _crop(model)
    shape, grey = picture_mask(data)
    shape, (r0, r1, c0, c1) = _crop(shape)
    model_w, model_h = model.shape[1] * cell, model.shape[0] * cell
    across = (size_mm / 1000) if size_mm else model_w
    per_pixel = across / shape.shape[1]          # metres a picture pixel stands for
    target = (max(1, round(shape.shape[1] * per_pixel / cell)), max(1, round(shape.shape[0] * per_pixel / cell)))
    shape = np.asarray(Image.fromarray(shape.astype(np.uint8) * 255).resize(target, Image.NEAREST)) > 127
    rows = max(model.shape[0], shape.shape[0]) + 20
    cols = max(model.shape[1], shape.shape[1]) + 20

    def placed(mask):
        out = np.zeros((rows, cols), dtype=bool)
        top, left = (rows - mask.shape[0]) // 2, (cols - mask.shape[1]) // 2
        out[top:top + mask.shape[0], left:left + mask.shape[1]] = mask
        return out
    a, b = placed(model), placed(shape)
    extra, lacking = a & ~b, b & ~a
    out_far = ndimage.distance_transform_edt(~b)         # how far each cell is from the picture's shape
    in_far = ndimage.distance_transform_edt(~a)          # and from the model's
    worst_out = float((out_far * extra).max()) * cell
    worst_in = float((in_far * lacking).max()) * cell

    def where(values, mask):
        if not mask.any():
            return None
        r, c = np.unravel_index(int(np.argmax(values * mask)), mask.shape)
        return [round(float(c - cols / 2) * cell * 1000, 1), round(float(rows / 2 - r) * cell * 1000, 1)]      # mm from the middle, along right and up
    union = int((a | b).sum()) or 1
    found = {'side': side, 'scaled': 'to size_mm' if size_mm else 'to the model\'s width: only the shape is compared, not the size',
             'model_mm': [round(model_w * 1000, 2), round(model_h * 1000, 2)],
             'picture_mm': [round(shape.shape[1] * cell * 1000, 2), round(shape.shape[0] * cell * 1000, 2)],
             'mismatch_share': round(float((extra | lacking).sum()) / union, 4),
             'model_outside_mm': round(worst_out * 1000, 2), 'model_outside_at_mm': where(out_far, extra),
             'model_short_mm': round(worst_in * 1000, 2), 'model_short_at_mm': where(in_far, lacking)}
    found['height_difference_mm'] = round((model_h - shape.shape[0] * cell) * 1000, 2)
    # the overlay: the photo, scaled and placed as compared, with the two kinds of difference coloured and the model's outline on top
    photo = Image.fromarray(grey[r0:r1 + 1, c0:c1 + 1]).resize(target, Image.LANCZOS)
    canvas = np.full((rows, cols), 255, dtype=np.uint8)
    top, left = (rows - target[1]) // 2, (cols - target[0]) // 2
    canvas[top:top + target[1], left:left + target[0]] = np.asarray(photo)
    rgb = np.stack([canvas] * 3, axis=-1).astype(float) * 0.55 + 255 * 0.45
    rgb[extra] = (215, 50, 40)
    rgb[lacking] = (40, 90, 210)
    edge = a & ~ndimage.binary_erosion(a, iterations=1)
    rgb[ndimage.binary_dilation(edge, iterations=1)] = (255, 150, 0)
    picture = Image.fromarray(rgb.astype(np.uint8))
    if max(picture.size) > 900:
        factor = 900 / max(picture.size)
        picture = picture.resize((round(picture.width * factor), round(picture.height * factor)), Image.LANCZOS)
    buffer = io.BytesIO()
    picture.save(buffer, format='PNG', optimize=True)
    found['image'] = {'mime': 'image/png', 'base64': base64.b64encode(buffer.getvalue()).decode('ascii')}
    found['legend'] = 'orange: the model\'s outline; red: the model sticks out past the picture; blue: the picture has more than the model'
    return found


def read_picture(root, model_path: str, picture: str) -> bytes:
    """The picture's bytes: a path in the library, or beside the model, or data:image/...;base64,..."""
    text = str(picture or '').strip()
    if not text:
        raise ValueError('Give the picture: a path in the library (or beside the model), or data:image/png;base64,...')
    if text.startswith('data:'):
        return base64.b64decode(text.split(',', 1)[1])
    root = Path(root)
    for place in (root / text, root / Path(model_path).parent / text, root / Path(model_path).parent / 'harness' / 'attachments' / text):
        try:
            place.resolve().relative_to(root.resolve())
        except ValueError:
            continue
        if place.is_file():
            return place.read_bytes()
    raise ValueError(f'There is no picture {text!r} in the library or beside the model.')


def answer_note(found: dict) -> str:
    """One line for the agent: what to change, in mm."""
    parts = []
    if found['model_outside_mm'] > 0.5:
        parts.append(f'the model sticks out up to {found["model_outside_mm"]:g} mm past the picture at {found["model_outside_at_mm"]} mm')
    if found['model_short_mm'] > 0.5:
        parts.append(f'it falls short up to {found["model_short_mm"]:g} mm at {found["model_short_at_mm"]} mm')
    if abs(found['height_difference_mm']) > 0.5:
        parts.append(f'it is {abs(found["height_difference_mm"]):g} mm {"taller" if found["height_difference_mm"] > 0 else "lower"} than the picture')
    if not parts:
        return f'The outlines match within half a millimetre ({found["mismatch_share"] * 100:.1f} % of the area differs).'
    return '; '.join(parts).capitalize() + f' ({found["mismatch_share"] * 100:.1f} % of the area differs; places are mm from the middle, along the view\'s right and up).'
