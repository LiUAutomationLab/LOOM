"""A picture of a built model, drawn on the server: no browser, no graphics card.

Outside agents (over MCP) and tests need to *see* a model. The Studio's own 3D view is drawn by the browser, which an agent does not have,
so this draws the same meshes (`vertices`, `triangles`, `color` of each body the kernel tessellated) with the painter's method: every
triangle projected, sorted far to near, filled with its body's colour shaded by how much it faces the light. Drawn at twice the size and
scaled down, so edges are smooth. A few seconds at most for a large model; a model with more triangles than `MAX_TRIANGLES` is drawn
from an even sample of them and says so.

    png, facts = picture(meshes, view='iso', width=800, height=600)
"""
from __future__ import annotations

import io

VIEWS = {   # direction from the model towards the eye, and which way is up on the picture (z up, as the Studio's default)
    'iso': ((1.0, -1.0, 0.8), (0, 0, 1)),
    'front': ((0.0, -1.0, 0.0), (0, 0, 1)),
    'back': ((0.0, 1.0, 0.0), (0, 0, 1)),
    'right': ((1.0, 0.0, 0.0), (0, 0, 1)),
    'left': ((-1.0, 0.0, 0.0), (0, 0, 1)),
    'top': ((0.0, 0.0, 1.0), (0, 1, 0)),
    'bottom': ((0.0, 0.0, -1.0), (0, -1, 0)),
}
MAX_TRIANGLES = 400_000
MAX_SIDE = 1600
BACKGROUND = (246, 247, 249)
DEFAULT_COLOUR = (150, 160, 175)


def _colour(text) -> tuple:
    text = str(text or '').strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(ch * 2 for ch in text)
    try:
        return tuple(int(text[index:index + 2], 16) for index in (0, 2, 4)) if len(text) == 6 else DEFAULT_COLOUR
    except ValueError:
        return DEFAULT_COLOUR


def picture(meshes, *, view: str = 'iso', width: int = 800, height: int = 600, hidden: tuple = ()) -> tuple[bytes, dict]:
    """(PNG bytes, facts) for the meshes seen from `view`. `hidden` names bodies (label or id) left out. Raises ValueError for nothing to draw."""
    import numpy as np
    from PIL import Image, ImageDraw

    if view not in VIEWS:
        raise ValueError(f'View is one of {", ".join(VIEWS)}.')
    width, height = max(64, min(int(width), MAX_SIDE)), max(64, min(int(height), MAX_SIDE))
    parts, colours, drawn = [], [], []
    for mesh in meshes or []:
        if not isinstance(mesh, dict) or mesh.get('label') in hidden or mesh.get('id') in hidden:
            continue
        vertices, triangles = mesh.get('vertices'), mesh.get('triangles')
        if not vertices or not triangles:
            continue
        try:
            points = np.asarray(vertices, dtype=float).reshape(-1, 3)
            faces = np.asarray(triangles, dtype=np.int64).reshape(-1, 3)
        except (ValueError, TypeError):
            continue
        faces = faces[(faces >= 0).all(axis=1) & (faces < len(points)).all(axis=1)]
        if not len(faces):
            continue
        parts.append(points[faces])          # (n, 3 corners, xyz)
        colours.append(np.repeat(np.asarray([_colour(mesh.get('color'))], dtype=float), len(faces), axis=0))
        drawn.append(str(mesh.get('label') or mesh.get('id') or ''))
    if not parts:
        raise ValueError('The model has no faces to draw (it built no solids or surfaces).')
    corners, colour = np.concatenate(parts), np.concatenate(colours)
    total = len(corners)
    sampled = total > MAX_TRIANGLES
    if sampled:
        keep = np.linspace(0, total - 1, MAX_TRIANGLES).astype(np.int64)
        corners, colour = corners[keep], colour[keep]

    eye, up = (np.asarray(value, dtype=float) for value in VIEWS[view])
    forward = eye / np.linalg.norm(eye)
    right = np.cross(up, forward)
    right /= np.linalg.norm(right)
    upward = np.cross(forward, right)
    lows, highs = corners.reshape(-1, 3).min(axis=0), corners.reshape(-1, 3).max(axis=0)
    centre = (lows + highs) / 2
    flat = corners - centre
    x, y, depth = flat @ right, flat @ upward, flat @ forward   # depth grows towards the eye

    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    good = lengths > 0
    normals[good] /= lengths[good, None]
    light = forward * 0.75 + upward * 0.45 + right * 0.25
    light /= np.linalg.norm(light)
    facing = normals @ forward
    lambert = np.abs(normals @ light)   # open shells and surfaces are lit from both sides
    shade = np.clip(0.38 + 0.62 * lambert, 0, 1)
    shade = np.where(facing < 0, shade * 0.8, shade)   # a back face seen through an opening is a little darker
    fill = np.clip(colour * shade[:, None], 0, 255).astype(np.uint8)

    scale_factor = 2
    big_w, big_h = width * scale_factor, height * scale_factor
    span_x, span_y = float(x.max() - x.min()) or 1.0, float(y.max() - y.min()) or 1.0
    scale = 0.9 * min(big_w / span_x, big_h / span_y)
    mid_x, mid_y = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    screen_x = (x - mid_x) * scale + big_w / 2
    screen_y = big_h / 2 - (y - mid_y) * scale

    # Sorting whole triangles by their middle draws a big face over a small one in front of it (a table top over the top of a leg).
    # Large triangles are cut into four, a few times, until each is small on the picture: then the order is right almost everywhere.
    budget = MAX_TRIANGLES * 3
    for _ in range(6):
        edges = np.stack([np.hypot(screen_x[:, a] - screen_x[:, b], screen_y[:, a] - screen_y[:, b]) for a, b in ((0, 1), (1, 2), (2, 0))], axis=1).max(axis=1)
        big = edges > 24 * scale_factor
        if not big.any() or len(depth) + 3 * int(big.sum()) > budget:
            break
        def split(values):
            a, b, c = values[big, 0], values[big, 1], values[big, 2]
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            pieces = [np.stack(row, axis=1) for row in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
            return np.concatenate([values[~big], *pieces])
        screen_x, screen_y, depth = split(screen_x), split(screen_y), split(depth)
        fill = np.concatenate([fill[~big], *[fill[big]] * 4])
    order = np.argsort(depth.mean(axis=1))   # far first
    image = Image.new('RGB', (big_w, big_h), BACKGROUND)
    pen = ImageDraw.Draw(image)
    sx, sy = screen_x.tolist(), screen_y.tolist()
    rgb = [tuple(row) for row in fill.tolist()]
    for index in order.tolist():
        a, b = sx[index], sy[index]
        pen.polygon([(a[0], b[0]), (a[1], b[1]), (a[2], b[2])], fill=rgb[index], outline=rgb[index])
    image = image.resize((width, height), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    size = highs - lows
    facts = {'view': view, 'width': width, 'height': height, 'bodies': len(drawn), 'triangles': int(total), 'sampled': bool(sampled),
             'size_m': [round(float(value), 6) for value in size], 'bounds_m': [round(float(value), 6) for value in (*lows, *highs)]}
    return buffer.getvalue(), facts
