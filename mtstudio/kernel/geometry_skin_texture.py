"""Grip texture on any skin (surfacing audit gap 20): dots or ribs laid out over the skin itself, so they stay evenly spaced on a lofted or free form, then raised or cut."""
from __future__ import annotations

import math

import numpy as np

from mtstudio.kernel.geometry_curve_shape import _Walker, _fewest, _recipe

MOST = 1500


def _walk(walker, place, way, distance, step):
    """Straight over the skin: (the place after `distance`, the way it goes on there), or None where the skin ends or turns sharply."""
    count = max(2, math.ceil(distance / step))
    way = way / np.linalg.norm(way) * (distance / count)
    for _ in range(count):
        try:
            new = walker.step(place, way)
        except ValueError:      # a sharp edge: the texture stops there
            return None
        if new is None:
            return None
        way = way - (way @ new[1]) * new[1]
        way *= distance / count / np.linalg.norm(way)
        place = new
    return place, way


def _line(walker, place, way, pitch, half, step):
    """The places every pitch both ways from one, with their number and the way the line runs there."""
    out = [(0, place, way)]
    for sign in (1, -1):
        here, go = place, sign * way
        for k in range(1, math.floor(half / pitch + 1e-9) + 1):
            new = _walk(walker, here, go, pitch, step)
            if new is None:
                break
            here, go = new
            out.append((sign * k, here, sign * go))
    return sorted(out, key=lambda row: row[0])


def _rims(shape):
    """The edges a bump must keep clear of: where the skin ends or bends sharply."""
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_design_curves import _compound
    from mtstudio.kernel.geometry_wall import sharp_edges
    edges = [edge for edge in sharp_edges(shape) if not BRep_Tool.Degenerated_s(edge)]
    return _compound(edges) if edges else None


def layout(shape, at, way, style, pitch, width, length, round_patch, reach):
    """The rows of the texture over the skin round a place: [[(place on the skin, its normal)]], every bump `reach` clear of the rim of the skin."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from mtstudio.kernel.geometry_surface_recipes import vertex
    walker, step = _Walker(shape), max(pitch / 6, 2e-4)
    start = walker.nearest(at)
    if np.linalg.norm(start[0] - np.array(at)) > 2e-4:
        raise ValueError('Click on the part where the middle of the texture goes')
    normal = start[1]
    along = np.array(way, float)
    along = along - (along @ normal) * normal
    if np.linalg.norm(along) < 1e-6:
        raise ValueError('The rows cannot run straight into the skin there: choose another direction')
    along /= np.linalg.norm(along)
    across = np.cross(normal, along)
    ribs = style == 'ribs'
    spacing = pitch if ribs else pitch * math.sqrt(3) / 2      # dots sit in each other's gaps
    rims = _rims(shape)
    kept, rows = [], []

    def free(p):
        return rims is None or BRepExtrema_DistShapeShape(vertex([float(c) for c in p]), rims).Value() > reach

    def within(u, v):
        return (2 * u / length) ** 2 + (2 * v / width) ** 2 <= 1 + 1e-9 if round_patch else abs(u) <= length / 2 + 1e-9 and abs(v) <= width / 2 + 1e-9
    for number, place, side in _line(walker, start, across, spacing, width / 2, step):
        v = number * spacing
        half = length / 2 * (math.sqrt(max(0.0, 1 - (2 * v / width) ** 2)) if round_patch and ribs else 1.0)
        if half < pitch / 2:
            continue
        dot = min(pitch, half / 6) if ribs else pitch      # a rib is followed closely, to its own end
        go = np.cross(side, place[1])
        shift = 0.5 if number % 2 and not ribs else 0.0
        if shift:
            moved = _walk(walker, place, go, dot / 2, step)
            if moved is None:
                continue
            place, go = moved
        row, pieces = [], []
        for k, spot, _ in _line(walker, place, go / np.linalg.norm(go), dot, half + (0.0 if ribs else dot), step):
            if not ribs and not within((k + shift) * dot, v) or not free(spot[0]):
                if row:
                    pieces.append(row)
                row = []
                continue
            if not ribs and any(np.linalg.norm(spot[0] - other) < 0.7 * pitch for other in kept):
                continue
            kept.append(spot[0])
            row.append((spot[0], spot[1]))
        if row:
            pieces.append(row)
        rows += pieces
    return rows


def texture(shape, s):
    """The body with the texture raised from its skin or cut into it."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_bodies import _volume
    from mtstudio.kernel.occ_compat import list_of_shape
    from OCP.BRepCheck import BRepCheck_Analyzer
    size, height, cut = s['size'], s['height'], s['side'] == 'cut'
    radius = (size * size / 4 + height * height) / (2 * height)      # the ball whose cap is `size` wide and `height` high
    middle = (radius - height) * (1 if cut else -1)                  # its middle, along the normal from the skin
    dots = s['style'] == 'dots'
    count = s['width'] / s['pitch'] * (s['length'] / s['pitch'] * 2 / math.sqrt(3) if dots else 1) * (math.pi / 4 if s['round'] and dots else 1)
    if count > MOST:
        raise ValueError(f'That texture has about {count:.0f} {s["style"]}; up to {MOST} can be made as real shapes. Take a larger pitch or a smaller patch')
    rows = layout(shape, s['at'], s['way'], s['style'], s['pitch'], s['width'], s['length'], s['round'], size / 2 + min(size, s['pitch'] - size) / 4)
    tools = []
    if dots:
        for row in rows:
            for p, normal in row:
                tools.append(BRepPrimAPI_MakeSphere(gp_Pnt(*(float(c) for c in p + middle * normal)), radius).Shape())
    else:
        from mtstudio.kernel.geometry_kernel import build_shape
        for row in rows:
            if len(row) < 4:
                continue
            points = np.array([p + middle * normal for p, normal in row])
            poles, _ = _fewest(points, 3, False, 5e-6, most=max(5, min(40, len(row))))
            tools.append(build_shape({'op': 'pipe', 'points': [points[0].tolist(), points[-1].tolist()], 'radius': radius, 'curve': _recipe(poles, 3)}))
    if not tools:
        raise ValueError('No texture fits there: the patch is smaller than one step, or too near an edge')
    work = BRepAlgoAPI_Cut() if cut else BRepAlgoAPI_Fuse()
    one, many = list_of_shape(), list_of_shape()
    one.Append(shape)
    for tool in tools:
        many.Append(tool)
    work.SetArguments(one)
    work.SetTools(many)
    work.SetRunParallel(True)
    work.Build()
    if not work.IsDone():
        raise ValueError('The texture could not be joined to the skin')
    made, before, after = work.Shape(), _volume(shape), _volume(work.Shape())
    if not BRepCheck_Analyzer(made).IsValid() or (after >= before if cut else after <= before):
        raise ValueError('The texture could not be joined to the skin: take lower bumps, or keep it further from the edges')
    return made
