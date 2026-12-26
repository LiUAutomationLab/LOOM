"""A designer's camera on a built model, drawn on the server (docs/harness/24): look from anywhere, orbit, pan, zoom, fit an item, cut a
section, show the model's paths and points, and pick what is under a pixel.

`snapshot.picture` draws from seven fixed sides. An agent that checks a path it made, or looks inside a part, needs what a person does in
the 3D view: turn the model, come closer, slide sideways, cut it open. This draws the same meshes the same way (the painter's method:
triangles projected, sorted far to near, shaded by how much they face the light) through a `Camera`, and also draws a hit map: the
triangle under each pixel, so `pick` says which body and which face a pixel shows and where on it, in model coordinates.

    camera = Camera.fit(scene)                       # the whole model, from the iso side
    camera = camera.orbit(30, -10).zoom(2).pan(0.1, 0)
    png, facts, hits = render(scene, camera, width=800, height=600, paths=True)
    pick(scene, camera, hits, x=400, y=300)          # {'body': 'leg', 'face': 3, 'point_mm': [...]}

The camera is orthographic, as a CAD view is: `height` is how much of the model fits top to bottom (metres). Lengths are metres inside,
millimetres in what the tools report.
"""
from __future__ import annotations

import io
import math
from dataclasses import dataclass, replace

from mtstudio.harness.snapshot import BACKGROUND, MAX_SIDE, MAX_TRIANGLES, VIEWS, _colour

PATH_COLOURS = [(214, 39, 40), (31, 119, 180), (44, 160, 44), (255, 127, 14), (148, 103, 189), (23, 190, 207), (227, 119, 194)]
HIGHLIGHT = (255, 170, 0)
MARK = (200, 0, 120)
SCALE = 2          # drawn at twice the size and scaled down, so edges are smooth


@dataclass(frozen=True)
class Camera:
    """Looking at `target` from the side `direction` points to (from the target towards the eye), `up` upwards on the picture, with
    `height` metres of the model fitting top to bottom."""
    target: tuple = (0.0, 0.0, 0.0)
    direction: tuple = VIEWS['iso'][0]
    up: tuple = (0.0, 0.0, 1.0)
    height: float = 0.1

    # ----- the frame -----
    def axes(self):
        import numpy as np
        forward = np.asarray(self.direction, dtype=float)
        forward /= np.linalg.norm(forward)
        up = np.asarray(self.up, dtype=float)
        right = np.cross(up, forward)
        if np.linalg.norm(right) < 1e-9:        # looking straight along `up`: any sideways direction will do
            right = np.cross((0.0, 1.0, 0.0) if abs(forward[1]) < 0.9 else (1.0, 0.0, 0.0), forward)
        right /= np.linalg.norm(right)
        return right, np.cross(forward, right), forward

    def as_dict(self) -> dict:
        return {'target_mm': [round(v * 1000, 3) for v in self.target], 'direction': [round(v, 4) for v in _unit(self.direction)],
                'up': [round(v, 4) for v in _unit(self.up)], 'height_mm': round(self.height * 1000, 3)}

    # ----- moves -----
    @classmethod
    def from_view(cls, view: str, box) -> 'Camera':
        if view not in VIEWS:
            raise ValueError(f'View is one of {", ".join(VIEWS)}.')
        direction, up = VIEWS[view]
        return cls(direction=tuple(float(v) for v in direction), up=tuple(float(v) for v in up)).fit_box(box)

    def fit_box(self, box, margin: float = 1.1) -> 'Camera':
        """The same direction, the box filling the picture. `box` is [x0, y0, z0, x1, y1, z1] in metres."""
        import numpy as np
        lows, highs = np.asarray(box[:3], dtype=float), np.asarray(box[3:], dtype=float)
        right, upward, _ = self.axes()
        corners = np.array([[x, y, z] for x in (lows[0], highs[0]) for y in (lows[1], highs[1]) for z in (lows[2], highs[2])])
        centre = (lows + highs) / 2
        across, tall = np.ptp(corners @ right), np.ptp(corners @ upward)
        aspect = 4 / 3
        height = max(tall, across / aspect, 1e-6) * margin
        return replace(self, target=tuple(float(v) for v in centre), height=float(height))

    def orbit(self, right_deg: float = 0.0, up_deg: float = 0.0) -> 'Camera':
        """Turn the view about the target, as dragging in the 3D view does: `right_deg` about the model's up axis (the eye moves to the
        right), `up_deg` up over the top (the eye rises). The model's up stays up."""
        import numpy as np
        world_up = np.asarray(self.up, dtype=float)
        world_up /= np.linalg.norm(world_up)
        eye = np.asarray(_unit(self.direction))
        eye = _rotate(eye, world_up, math.radians(right_deg))
        side = np.cross(world_up, eye)
        if np.linalg.norm(side) > 1e-9:
            turned = _rotate(eye, side / np.linalg.norm(side), -math.radians(up_deg))
            if abs(float(turned @ world_up)) < 0.999:      # never quite over the pole, where up is undefined
                eye = turned
        return replace(self, direction=tuple(float(v) for v in eye))

    def zoom(self, factor: float) -> 'Camera':
        """`factor` 2 is twice as close (half as much fits), 0.5 twice as far."""
        if not factor or factor <= 0:
            raise ValueError('Zoom is a factor above 0: 2 comes twice as close, 0.5 goes twice as far.')
        return replace(self, height=self.height / float(factor))

    def pan(self, right: float = 0.0, up: float = 0.0) -> 'Camera':
        """Slide the view: `right` and `up` are shares of the picture's height (0.5 moves half a picture), as dragging with the middle button."""
        import numpy as np
        across, upward, _ = self.axes()
        moved = np.asarray(self.target) + (across * right + upward * up) * self.height
        return replace(self, target=tuple(float(v) for v in moved))

    def look_at(self, point) -> 'Camera':
        return replace(self, target=tuple(float(v) for v in point))


def see_through(mesh: dict) -> float:
    """How solid a body is drawn: its opacity, with a little colour left to a very clear one so it can still be seen."""
    try:
        return min(1.0, max(0.2, float(mesh.get('opacity', 1) or 1)))
    except (TypeError, ValueError):
        return 1.0


def _unit(v):
    length = math.sqrt(sum(float(c) * float(c) for c in v)) or 1.0
    return [float(c) / length for c in v]


def _rotate(vector, axis, angle):
    """Rodrigues' rotation of `vector` about the unit `axis` by `angle` radians."""
    import numpy as np
    vector, axis = np.asarray(vector, dtype=float), np.asarray(axis, dtype=float)
    return vector * math.cos(angle) + np.cross(axis, vector) * math.sin(angle) + axis * (axis @ vector) * (1 - math.cos(angle))


# ---- the scene ---------------------------------------------------------------------------------------------------------------------
def _plane(row: dict) -> bool:
    """Whether a curve is the square drawn for a reference plane (mt_value_evaluator.project_datums)."""
    made = row.get('provenance') or {}
    return bool(made.get('datum')) and made.get('element_type') == 'Plane'


def scene_of(wireframe: dict) -> dict:
    """What can be drawn from a build's wireframe: the bodies (with their faces' triangle ranges), the paths (curves) and the points."""
    bodies = []
    for mesh in wireframe.get('meshes') or []:
        if isinstance(mesh, dict) and mesh.get('vertices') and mesh.get('triangles'):
            bodies.append(mesh)
    paths = [row for row in wireframe.get('curves') or [] if isinstance(row, dict) and len(row.get('points') or []) >= 2
             and not (bodies and _plane(row))]   # a plane no feature reads is a 200 mm square over the model, and the view was fitted to it (bug 20261213-ad63fbf0)
    paths += [{'id': row.get('id'), 'points': [row['start'], row['end']]} for row in wireframe.get('edges') or []
              if isinstance(row, dict) and row.get('start') and row.get('end')]
    points = [row for row in wireframe.get('points') or [] if isinstance(row, dict) and (row.get('position') or row.get('point') or row.get('xyz'))]
    edges = [[row['start'], row['end']] for row in wireframe.get('edges') or [] if isinstance(row, dict) and row.get('start') and row.get('end')]
    return {'bodies': bodies, 'paths': paths, 'points': points, 'edges': edges}


def name_of(mesh: dict) -> str:
    return str(mesh.get('label') or mesh.get('id') or '')


def box_of(scene: dict, names: tuple = ()) -> list | None:
    """[x0, y0, z0, x1, y1, z1] in metres of the bodies (or only those named, by label or id; a path's id names it too)."""
    import numpy as np
    chosen = [m for m in scene['bodies'] if not names or name_of(m) in names or m.get('id') in names]
    stacks = [np.asarray(m['vertices'], dtype=float).reshape(-1, 3) for m in chosen]
    stacks += [np.asarray(p['points'], dtype=float).reshape(-1, 3) for p in scene['paths'] if not names or p.get('id') in names]
    if not stacks:
        return None
    every = np.concatenate(stacks)
    return [*every.min(axis=0).tolist(), *every.max(axis=0).tolist()]


def names(scene: dict) -> dict:
    return {'bodies': [name_of(m) for m in scene['bodies']], 'paths': [str(p.get('id') or '') for p in scene['paths']]}


STRIPES = 24      # bands over the half circle a surface can mirror


# ---- drawing -----------------------------------------------------------------------------------------------------------------------
def render(scene: dict, camera: Camera, *, width: int = 800, height: int = 600, hidden: tuple = (), only: tuple = (), highlight: tuple = (),
           section: dict | None = None, paths: bool = True, marks: list | None = None, axes: bool = True, outlines: bool = False, stripes: bool = False,
           values: dict | None = None, light: dict | None = None):
    """(PNG bytes, facts, hits) of the scene through the camera. `hidden` leaves bodies out, `only` draws just these, `highlight` draws
    these in a strong colour; `section` {'normal': [x, y, z], 'point_m': [x, y, z]} takes away what lies on the normal's side of that plane;
    `stripes` draws the zebra: light and dark bands as a shiny skin mirrors them, from each body's `normals` (one per vertex, else the triangle's own);
    `paths` draws the model's curves on top, numbered; `marks` are [x, y, z] points in metres drawn as numbered dots. `hits` maps each
    pixel to the triangle it shows, for `pick`. `values` {'min', 'max', 'reverse'} colours each body by its own `values` (one per vertex), blue
    at min to red at max (the other way with reverse): a curvature picture. `light` {'direction': [x, y, z] towards the key light in the model's
    frame, 'key', 'ambient'} lights the skin as the window's Review > View > Light does; empty keeps the light that follows the camera."""
    import numpy as np
    from PIL import Image, ImageDraw

    width, height = max(64, min(int(width), MAX_SIDE)), max(64, min(int(height), MAX_SIDE))
    big_w, big_h = width * SCALE, height * SCALE
    right, upward, forward = camera.axes()
    target = np.asarray(camera.target, dtype=float)
    scale = big_h / camera.height                   # pixels per metre
    normal_list, value_list = [], []
    corners_list, colour_list, owner_list, face_list, drawn, solidity = [], [], [], [], [], []      # solidity: 1, or less for a see-through body
    for index, mesh in enumerate(scene['bodies']):
        label = name_of(mesh)
        if label in hidden or mesh.get('id') in hidden or (only and label not in only and mesh.get('id') not in only):
            continue
        try:
            points = np.asarray(mesh['vertices'], dtype=float).reshape(-1, 3)
            faces = np.asarray(mesh['triangles'], dtype=np.int64).reshape(-1, 3)
        except (ValueError, TypeError):
            continue
        keep = (faces >= 0).all(axis=1) & (faces < len(points)).all(axis=1)
        face_of = np.zeros(len(faces), dtype=np.int64)
        ends = mesh.get('face_ends') or []
        if ends:
            face_of = np.searchsorted(np.asarray(ends, dtype=np.int64), np.arange(len(faces)), side='right')
        faces, face_of = faces[keep], face_of[keep]
        if not len(faces):
            continue
        colour = HIGHLIGHT if (label in highlight or mesh.get('id') in highlight) else _colour(mesh.get('color'))
        corners_list.append(points[faces])
        if stripes:
            at_vertices = np.asarray(mesh.get('normals') or [], dtype=float).reshape(-1, 3)
            if len(at_vertices) == len(points):
                normal_list.append(at_vertices[faces])
            else:
                own = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
                normal_list.append(np.repeat(own[:, None, :], 3, axis=1))
        if values is not None:
            at_nodes = np.asarray(mesh.get('values') or [], dtype=float)
            value_list.append(at_nodes[faces].mean(axis=1) if len(at_nodes) == len(points) else np.full(len(faces), np.nan))
        solidity.append(1.0 if colour == HIGHLIGHT else see_through(mesh))
        colour_list.append(np.repeat(np.asarray([colour], dtype=float), len(faces), axis=0))
        owner_list.append(np.full(len(faces), index, dtype=np.int64))
        face_list.append(face_of)
        drawn.append(label)
    image = Image.new('RGB', (big_w, big_h), BACKGROUND)
    glass = Image.new('L', (big_w, big_h), 255) if any(value < 1 for value in solidity) else None      # how solid the body in front is, per pixel
    behind = image.copy() if glass else None                                                            # the picture without the see-through bodies
    hits = Image.new('RGB', (big_w, big_h), (0, 0, 0))      # triangle number + 1 in 24 bits; 0 is nothing
    triangle_owner = np.zeros(0, dtype=np.int64)
    triangle_face = np.zeros(0, dtype=np.int64)
    triangle_corners = np.zeros((0, 3, 3))
    sampled = False
    if corners_list:
        corners, colour = np.concatenate(corners_list), np.concatenate(colour_list)
        owner, face = np.concatenate(owner_list), np.concatenate(face_list)
        if values is not None:       # each triangle coloured by its value instead of its body's colour
            colour = ramp(np.concatenate(value_list), values['min'], values['max'], values.get('reverse', False))
        skin = np.concatenate(normal_list) if stripes else None
        if section:
            normal = np.asarray(section.get('normal') or (0, 0, 1), dtype=float)
            normal /= np.linalg.norm(normal) or 1.0
            point = np.asarray(section.get('point_m') or target, dtype=float)
            kept = ((corners.mean(axis=1) - point) @ normal) <= 0
            corners, colour, owner, face = corners[kept], colour[kept], owner[kept], face[kept]
            skin = skin[kept] if stripes else None
        if len(corners) > MAX_TRIANGLES:
            sampled = True
            keep = np.linspace(0, len(corners) - 1, MAX_TRIANGLES).astype(np.int64)
            corners, colour, owner, face = corners[keep], colour[keep], owner[keep], face[keep]
            skin = skin[keep] if stripes else None
        triangle_owner, triangle_face, triangle_corners = owner, face, corners
        flat = corners - target
        x, y, depth = flat @ right, flat @ upward, flat @ forward
        normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        good = lengths > 0
        normals[good] /= lengths[good, None]
        if light:
            aim = np.asarray(light['direction'], dtype=float)
            aim /= np.linalg.norm(aim)
            facing = np.where((normals @ forward < 0)[:, None], -normals, normals)         # the side the eye sees
            shade = np.clip(0.3 * float(light.get('ambient', 1.1)) + 0.7 * float(light.get('key', 1.0)) * np.clip(facing @ aim, 0, 1), 0, 1)
        else:
            headlight = forward * 0.75 + upward * 0.45 + right * 0.25
            headlight /= np.linalg.norm(headlight)
            shade = np.clip(0.38 + 0.62 * np.abs(normals @ headlight), 0, 1)
        shade = np.where(normals @ forward < 0, shade * 0.8, shade)
        fill = np.clip(colour * shade[:, None], 0, 255).astype(np.uint8)
        screen_x = x * scale + big_w / 2
        screen_y = big_h / 2 - y * scale
        number = np.arange(len(corners), dtype=np.int64)
        onscreen = ~(((screen_x < -big_w).all(axis=1)) | ((screen_x > 2 * big_w).all(axis=1)) | ((screen_y < -big_h).all(axis=1)) | ((screen_y > 2 * big_h).all(axis=1)))
        screen_x, screen_y, depth, fill, number = screen_x[onscreen], screen_y[onscreen], depth[onscreen], fill[onscreen], number[onscreen]
        mirror = [(skin[onscreen] @ axis) for axis in (right, upward, forward)] if stripes else []
        budget = MAX_TRIANGLES * 3
        for _ in range(6):          # big triangles cut into four until small on the picture, so far-to-near order is right almost everywhere
            if not len(depth):
                break
            edges = np.stack([np.hypot(screen_x[:, a] - screen_x[:, b], screen_y[:, a] - screen_y[:, b]) for a, b in ((0, 1), (1, 2), (2, 0))], axis=1).max(axis=1)
            big = edges > (6 if stripes else 24) * SCALE
            if not big.any() or len(depth) + 3 * int(big.sum()) > budget:
                break

            def split(values, big=big):
                a, b, c = values[big, 0], values[big, 1], values[big, 2]
                ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
                pieces = [np.stack(row, axis=1) for row in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
                return np.concatenate([values[~big], *pieces])
            screen_x, screen_y, depth = split(screen_x), split(screen_y), split(depth)
            mirror = [split(values) for values in mirror]
            fill = np.concatenate([fill[~big], *[fill[big]] * 4])
            number = np.concatenate([number[~big], *[number[big]] * 4])
        if stripes:      # where the mirrored line of sight points, up and down, cut into bands
            a, b, c = (values.mean(axis=1) for values in mirror)
            size = np.sqrt(a * a + b * b + c * c)
            size[size == 0] = 1.0
            b, c = b / size, c / size
            angle = np.arcsin(np.clip(2 * c * b, -1, 1))
            fill = np.where((np.floor(angle / math.pi * STRIPES) % 2 == 0)[:, None], np.uint8(245), np.uint8(30)) * np.ones((1, 3), dtype=np.uint8)
        order = np.argsort(depth.mean(axis=1))
        pen, hit_pen = ImageDraw.Draw(image), ImageDraw.Draw(hits)
        glass_pen, behind_pen = (ImageDraw.Draw(glass), ImageDraw.Draw(behind)) if glass else (None, None)
        body_at = {index: at for at, index in enumerate(dict.fromkeys(int(one[0]) for one in owner_list))} if glass else {}
        sx, sy = screen_x.tolist(), screen_y.tolist()
        rgb = [tuple(row) for row in fill.tolist()]
        ids = (number + 1).tolist()
        for index in order.tolist():
            a, b = sx[index], sy[index]
            polygon = [(a[0], b[0]), (a[1], b[1]), (a[2], b[2])]
            pen.polygon(polygon, fill=rgb[index], outline=rgb[index])
            code = ids[index]
            if glass:
                clear = solidity[body_at[int(triangle_owner[code - 1])]]
                glass_pen.polygon(polygon, fill=round(clear * 255), outline=round(clear * 255))
                if clear >= 1:
                    behind_pen.polygon(polygon, fill=rgb[index], outline=rgb[index])
            hit_pen.polygon(polygon, fill=(code >> 16 & 255, code >> 8 & 255, code & 255))

    if glass:      # what stands behind or inside glass shows through it (a cork in the neck of a jar: the jar was drawn solid, 2026-12-14)
        image = Image.composite(image, behind, glass)
    pen = ImageDraw.Draw(image)
    shown_paths = []

    def to_screen(point):
        p = np.asarray(point, dtype=float) - target
        return float(p @ right * scale + big_w / 2), float(big_h / 2 - p @ upward * scale)
    if outlines:   # the solid's edges as plain lines, as a drawing shows them (front, top and side views read by their edges)
        for edge in scene.get('edges') or []:
            pen.line([to_screen(point) for point in edge], fill=(40, 44, 52), width=SCALE)
    if paths:
        for number_, path in enumerate(scene['paths']):
            if path.get('id') in hidden:
                continue
            colour = PATH_COLOURS[number_ % len(PATH_COLOURS)]
            line = [to_screen(p) for p in path['points']]
            pen.line(line, fill=colour, width=3 * SCALE, joint='curve')
            sx0, sy0 = line[0]
            pen.ellipse([sx0 - 5 * SCALE, sy0 - 5 * SCALE, sx0 + 5 * SCALE, sy0 + 5 * SCALE], outline=colour, width=2 * SCALE)    # the path's start
            _label(pen, line[len(line) // 2], f'P{number_ + 1}', colour)
            shown_paths.append({'n': number_ + 1, 'id': path.get('id'), 'start_mm': [round(v * 1000, 3) for v in path['points'][0]],
                                'end_mm': [round(v * 1000, 3) for v in path['points'][-1]], 'length_mm': round(_length(path['points']) * 1000, 3)})
    for number_, mark in enumerate(marks or []):
        sx0, sy0 = to_screen(mark)
        pen.ellipse([sx0 - 6 * SCALE, sy0 - 6 * SCALE, sx0 + 6 * SCALE, sy0 + 6 * SCALE], fill=MARK)
        _label(pen, (sx0 + 8 * SCALE, sy0 - 8 * SCALE), f'M{number_ + 1}', MARK)
    if axes:
        _triad(pen, right, upward, big_h)
    picture = image.resize((width, height), Image.LANCZOS)
    buffer = io.BytesIO()
    picture.save(buffer, format='PNG', optimize=True)
    in_view = _in_view(hits, triangle_owner, scene)
    facts = {'camera': camera.as_dict(), 'width': width, 'height': height, 'view_width_mm': round(camera.height * width / height * 1000, 3),
             'bodies_drawn': len(drawn), 'sampled': sampled, 'in_view': in_view, 'paths': shown_paths,
             'section': section and {'normal': _unit(section.get('normal') or (0, 0, 1)), 'point_mm': [round(v * 1000, 3) for v in (section.get('point_m') or camera.target)]}}
    return buffer.getvalue(), facts, {'image': hits, 'owner': triangle_owner, 'face': triangle_face, 'corners': triangle_corners}


def ramp(found, low, high, reverse=False):
    """An (n, 3) colour per value: blue at low, through cyan, green and yellow, to red at high (the other way with reverse); grey where there is none."""
    import numpy as np
    stops = np.asarray([(40, 70, 200), (40, 170, 220), (60, 180, 80), (240, 200, 40), (215, 50, 40)], dtype=float)
    share = np.clip((np.asarray(found, dtype=float) - low) / ((high - low) or 1.0), 0, 1)
    if reverse:
        share = 1 - share
    at = share * (len(stops) - 1)
    i = np.minimum(np.floor(np.nan_to_num(at)).astype(int), len(stops) - 2)
    w = (np.nan_to_num(at) - i)[:, None]
    out = stops[i] * (1 - w) + stops[i + 1] * w
    out[np.isnan(share)] = (150, 150, 150)
    return out


def _length(points) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # an older Pillow: its one small font
        return ImageFont.load_default()


def _label(pen, at, text, colour):
    x, y = at
    font = _font(13 * SCALE)
    left, top, right_, bottom = pen.textbbox((x + 3, y), text, font=font)
    pen.rectangle([left - 3, top - 2, right_ + 3, bottom + 2], fill=(255, 255, 255), outline=colour)
    pen.text((x + 3, y), text, fill=colour, font=font)


def _triad(pen, right, upward, big_h):
    """X, Y and Z drawn in the corner as the camera sees them, so a picture says which way it looks."""
    origin, length = (45 * SCALE, big_h - 45 * SCALE), 30 * SCALE
    for axis, colour, name in (((1, 0, 0), (214, 39, 40), 'X'), ((0, 1, 0), (44, 160, 44), 'Y'), ((0, 0, 1), (31, 119, 180), 'Z')):
        dx, dy = float(sum(a * b for a, b in zip(axis, right))), float(sum(a * b for a, b in zip(axis, upward)))
        end = (origin[0] + dx * length, origin[1] - dy * length)
        pen.line([origin, end], fill=colour, width=3 * SCALE)
        pen.text((end[0] + 3, end[1] - 8 * SCALE), name, fill=colour, font=_font(12 * SCALE))


def _in_view(hits, owner, scene) -> list:
    """The bodies the picture shows, most pixels first, with the box they fill on the picture (in its pixels) and their share of it."""
    import numpy as np
    codes = np.asarray(hits, dtype=np.int64)
    codes = (codes[..., 0] << 16) | (codes[..., 1] << 8) | codes[..., 2]
    shown = codes > 0
    if not shown.any() or not len(owner):
        return []
    body = np.full(codes.shape, -1, dtype=np.int64)
    body[shown] = owner[np.clip(codes[shown] - 1, 0, len(owner) - 1)]
    rows = []
    total = body.size
    for index in np.unique(body[body >= 0]).tolist():
        ys, xs = np.nonzero(body == index)
        rows.append({'body': name_of(scene['bodies'][index]), 'share': round(len(xs) / total, 4),
                     'box_px': [int(xs.min()) // SCALE, int(ys.min()) // SCALE, int(xs.max()) // SCALE, int(ys.max()) // SCALE]})
    rows.sort(key=lambda row: -row['share'])
    return rows[:40]


def pick(scene: dict, camera: Camera, hits: dict, x: float, y: float) -> dict:
    """What pixel (x, y) of the picture shows: the body, its face number, and the point on it in model coordinates (mm), from a ray through
    the pixel and the triangle the hit map names. {'body': None} when the pixel shows nothing."""
    import numpy as np
    image = hits['image']
    px, py = int(round(x * SCALE)), int(round(y * SCALE))
    if not (0 <= px < image.width and 0 <= py < image.height):
        raise ValueError(f'The pixel ({x}, {y}) is outside the picture ({image.width // SCALE} x {image.height // SCALE}).')
    r, g, b = image.getpixel((px, py))
    code = (r << 16) | (g << 8) | b
    if code == 0 or code - 1 >= len(hits['owner']):
        return {'body': None, 'pixel': [x, y]}
    triangle = code - 1
    right, upward, forward = camera.axes()
    scale = image.height / camera.height
    origin = np.asarray(camera.target) + right * ((px - image.width / 2) / scale) + upward * ((image.height / 2 - py) / scale)
    a, b_, c = hits['corners'][triangle]
    normal = np.cross(b_ - a, c - a)
    denominator = normal @ (-forward)
    point = origin if abs(denominator) < 1e-12 else origin + (-forward) * ((normal @ (a - origin)) / denominator)
    mesh = scene['bodies'][int(hits['owner'][triangle])]
    unit = normal / (np.linalg.norm(normal) or 1.0)
    return {'body': name_of(mesh), 'face': int(hits['face'][triangle]) + 1, 'faces': mesh.get('face_count'), 'pixel': [x, y],
            'point_mm': [round(float(v) * 1000, 3) for v in point], 'face_normal': [round(float(v), 4) for v in unit],
            'class': (mesh.get('authored_at') or {}).get('source_path'), 'material': mesh.get('material')}
