"""Navigation for a mobile robot, on a map made from the model: the floor plan as a grid, a route across it, and a drive along the route.

- `occupancy`: the grid map of a model (a hall, a cell, a room: any model, joints or none) with the things of the station's scene. Every part
  is cut by a band of heights (what the robot's body or its scanner meets) and what is left is drawn into square cells: taken, or free.
  The inside of a solid is taken too, so it is the floor plan made straight from the drawing (a 2D lidar would see the outlines only);
- `route`: the shortest way between two points for a round robot of a given radius, keeping a margin from walls where there is room (A* on
  the grid over eight neighbours, cells near a wall cost more, then the path is pulled straight wherever the straight line is free);
- `tour`: the order to visit several stops in (nearest first, then improved by swapping), with the route of each leg;
- `drive`: a two-wheel (differential) robot following the route by pure pursuit: it steers at a point a set distance ahead on the path,
  inside its speed, turn-rate and acceleration limits. The answer says how long the trip takes and how far it strayed;
- `nav2_files`: the map as ROS 2 Nav2 reads it (a PGM picture and its YAML), and a route as a list of poses.

The grid is in the model's own frame, metres. The map is still: nothing moves in it, and the drive does not sense, it follows the route.
"""
from __future__ import annotations

import heapq
import math

import numpy as np

from mtstudio.robotics.model import Robot, checked_scene

CELL = 0.05
CELLS_MOST = 640_000
BAND = (0.05, 1.5)
FREE, TAKEN = 0, 1


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


def _clip(polygon, axis, level, keep_above):
    """A convex polygon cut by the plane axis = level (Sutherland-Hodgman)."""
    out = []
    count = len(polygon)
    for i in range(count):
        a, b = polygon[i], polygon[(i + 1) % count]
        ina = (a[axis] >= level) if keep_above else (a[axis] <= level)
        inb = (b[axis] >= level) if keep_above else (b[axis] <= level)
        if ina:
            out.append(a)
        if ina != inb:
            t = (level - a[axis]) / (b[axis] - a[axis])
            out.append(a + (b - a) * t)
    return out


def _draw(grid, polygon, origin, cell):
    """Mark every cell a flat convex polygon (x, y) touches."""
    points = (np.asarray(polygon)[:, :2] - origin) / cell
    rows, columns = grid.shape
    count = len(points)
    for i in range(count):      # its edges, sampled finer than a cell
        a, b = points[i], points[(i + 1) % count]
        steps = max(1, int(math.ceil(np.linalg.norm(b - a) * 2)))
        along = a + (b - a) * np.linspace(0, 1, steps + 1)[:, None]
        ix, iy = np.floor(along[:, 0]).astype(int), np.floor(along[:, 1]).astype(int)
        ok = (ix >= 0) & (ix < columns) & (iy >= 0) & (iy < rows)
        grid[iy[ok], ix[ok]] = TAKEN
    if count < 3:
        return
    low, high = np.floor(points.min(axis=0)).astype(int), np.ceil(points.max(axis=0)).astype(int)
    x0, x1, y0, y1 = max(low[0], 0), min(high[0], columns), max(low[1], 0), min(high[1], rows)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return
    xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    inside_plus, inside_minus = np.ones(xs.shape, bool), np.ones(xs.shape, bool)
    for i in range(count):      # inside a convex polygon: on the same side of every edge
        a, b = points[i], points[(i + 1) % count]
        side = (b[0] - a[0]) * (ys - a[1]) - (b[1] - a[1]) * (xs - a[0])
        inside_plus &= side >= 0
        inside_minus &= side <= 0
    grid[y0:y1, x0:x1][inside_plus | inside_minus] = TAKEN


def _slice(vertices, triangles, level) -> np.ndarray:
    """Where a mesh crosses the height `level`: line pieces in x, y, shape (n, 2, 2)."""
    z = vertices[:, 2][triangles] - level
    z = np.where(z == 0.0, 1e-9, z)      # a corner exactly on the level counts as just above it, so every crossing face has two cut edges
    above = z > 0
    crossing = above.any(axis=1) & ~above.all(axis=1)
    if not crossing.any():
        return np.zeros((0, 2, 2))
    faces, z, above = triangles[crossing], z[crossing], above[crossing]
    points, cut = [], []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        with np.errstate(divide='ignore', invalid='ignore'):
            t = np.where(above[:, a] != above[:, b], z[:, a] / (z[:, a] - z[:, b]), 0.0)
        points.append((vertices[faces[:, a]] + (vertices[faces[:, b]] - vertices[faces[:, a]]) * t[:, None])[:, :2])
        cut.append(above[:, a] != above[:, b])
    points, cut = np.stack(points, axis=1), np.stack(cut, axis=1)
    order = np.argsort(~cut, axis=1, kind='stable')[:, :2]      # the two cut edges of each face
    return points[np.arange(len(points))[:, None], order]


def _fill(grid, pieces, origin, cell):
    """Mark the cells whose centre lies inside the closed outline made by line `pieces` (even-odd along every row). A row whose crossings
    do not pair up (an open surface) is left as it is."""
    if not len(pieces):
        return
    rows, columns = grid.shape
    x0, y0, x1, y1 = pieces[:, 0, 0], pieces[:, 0, 1], pieces[:, 1, 0], pieces[:, 1, 1]
    low_y, high_y = np.minimum(y0, y1), np.maximum(y0, y1)
    first = np.ceil((low_y - origin[1]) / cell - 0.5).astype(int)            # the rows whose centre line a piece crosses: low <= centre < high
    last = np.ceil((high_y - origin[1]) / cell - 0.5).astype(int) - 1
    first, last = np.maximum(first, 0), np.minimum(last, rows - 1)
    count = np.clip(last - first + 1, 0, None)
    if not count.sum():
        return
    index = np.repeat(np.arange(len(pieces)), count)
    row = first[index] + (np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count))
    centre = origin[1] + (row + 0.5) * cell
    x = x0[index] + (centre - y0[index]) / (y1[index] - y0[index]) * (x1[index] - x0[index])
    order = np.lexsort((x, row))
    row, x = row[order], x[order]
    starts = np.flatnonzero(np.r_[True, row[1:] != row[:-1]])
    ends = np.r_[starts[1:], len(row)]
    for begin, end in zip(starts, ends):
        if (end - begin) % 2:
            continue
        crossings = x[begin:end]
        for a, b in zip(crossings[0::2], crossings[1::2]):
            c0 = max(int(math.ceil((a - origin[0]) / cell - 0.5)), 0)
            c1 = min(int(math.ceil((b - origin[0]) / cell - 0.5)), columns)
            if c1 > c0:
                grid[row[begin], c0:c1] = TAKEN


INSIDE_AT = (0.02, 0.25, 0.5, 0.75, 0.98)      # where in the band a solid is cut to find its inside


def occupancy(robot: Robot, station: dict | None = None, cell: float = CELL, band=BAND, margin: float = 0.5, without: list | None = None,
              stop=None, progress=None) -> dict:
    """The grid map of the model's parts and the station's scene between two heights. `without` names parts and scene things left out (the
    mobile robot itself, say). {grid: rows of 0 (free) and 1 (taken), origin: [x, y] of the grid's corner, cell, rows, columns, band, taken_share}."""
    from mtstudio.robotics.grasp import scene_mesh
    if not 0.005 <= float(cell) <= 2:
        raise ValueError('cell is the size of a map square, from 0.005 to 2 m')
    low, high = (float(v) for v in band)
    if not high > low:
        raise ValueError('band is [lowest, highest] height in metres that counts as in the way, lowest first')
    leave = set(without or [])
    meshes = []
    for key, part in robot.source['parts'].items():
        if key in leave or robot.label(key) in leave or part.get('vertices') is None or not len(part['triangles']):
            continue
        meshes.append((np.asarray(part['vertices'], float).reshape(-1, 3), np.asarray(part['triangles'], int).reshape(-1, 3)))
    for item in checked_scene((station or {}).get('scene'))['objects']:
        if item['name'] not in leave:
            meshes.append(scene_mesh(item))
    if not meshes:
        raise ValueError('Nothing to map: the model has no parts and the scene is empty')
    everything = np.vstack([v for v, _ in meshes])
    corner = everything[:, :2].min(axis=0) - float(margin)
    far = everything[:, :2].max(axis=0) + float(margin)
    columns, rows = (int(math.ceil(v)) for v in (far - corner) / float(cell))
    if rows * columns > CELLS_MOST:
        raise ValueError(f'The map would have {rows * columns:,} cells ({columns} x {rows}): use a larger cell (at least {math.sqrt((far - corner).prod() / CELLS_MOST):.3f} m here)')
    grid = np.zeros((max(rows, 1), max(columns, 1)), np.uint8)
    done, total = 0, sum(len(f) for _, f in meshes)
    for vertices, triangles in meshes:
        heights = vertices[:, 2][triangles]
        crossing = (heights.max(axis=1) >= low) & (heights.min(axis=1) <= high)
        for triangle in triangles[crossing]:
            polygon = [vertices[i] for i in triangle]
            polygon = _clip(polygon, 2, low, True)
            polygon = _clip(polygon, 2, high, False) if polygon else polygon
            if len(polygon) >= 2:
                _draw(grid, polygon, corner, float(cell))
        # the faces alone leave a tall solid as an outline with a free inside (a rack, a wall thicker than a cell): a goal could be set
        # inside it and the free share was too large. Cut the solid at a few heights of the band and take what lies inside each cut
        bottom, top = max(low, float(vertices[:, 2].min())), min(high, float(vertices[:, 2].max()))
        if top - bottom > 1e-6:
            for share in INSIDE_AT:
                _fill(grid, _slice(vertices, triangles, bottom + (top - bottom) * share), corner, float(cell))
        done += len(triangles)
        _stopped(stop)
        if progress:
            progress(f'{done:,} of {total:,} faces')
    return {'grid': grid, 'origin': [float(corner[0]), float(corner[1])], 'cell': float(cell), 'rows': int(grid.shape[0]), 'columns': int(grid.shape[1]),
            'band': [low, high], 'taken_share': round(float(grid.mean()), 4), 'size': [round(float(columns * cell), 3), round(float(rows * cell), 3)]}


def _cell_of(map_, point):
    x, y = (float(point[0]) - map_['origin'][0]) / map_['cell'], (float(point[1]) - map_['origin'][1]) / map_['cell']
    return int(math.floor(y)), int(math.floor(x))


def _point_of(map_, row, column):
    return [map_['origin'][0] + (column + 0.5) * map_['cell'], map_['origin'][1] + (row + 0.5) * map_['cell']]


def clearance(map_) -> np.ndarray:
    """Metres from every cell's middle to the nearest taken cell."""
    from scipy import ndimage
    grid = np.asarray(map_['grid'])
    if not grid.any():
        return np.full(grid.shape, 1e9)
    return ndimage.distance_transform_edt(grid == FREE) * map_['cell']


def _line_free(blocked, a, b) -> bool:
    (r0, c0), (r1, c1) = a, b
    steps = int(max(abs(r1 - r0), abs(c1 - c0)) * 2) + 1
    rows = np.rint(np.linspace(r0, r1, steps + 1)).astype(int)
    columns = np.rint(np.linspace(c0, c1, steps + 1)).astype(int)
    return not blocked[rows, columns].any()


def _place(map_, point, blocked, what):
    row, column = _cell_of(map_, point)
    rows, columns = blocked.shape
    if not (0 <= row < rows and 0 <= column < columns):
        raise ValueError(f'The {what} ({point[0]:g}, {point[1]:g}) is off the map (x {map_["origin"][0]:.2f} to {map_["origin"][0] + columns * map_["cell"]:.2f}, '
                         f'y {map_["origin"][1]:.2f} to {map_["origin"][1] + rows * map_["cell"]:.2f})')
    return row, column


def route(map_, start, goal, radius: float = 0.25, keep_off: float = 0.3, stop=None) -> dict:
    """The shortest way from `start` to `goal` ([x, y] in metres) for a round robot of `radius`. `keep_off` is the extra distance from walls
    the route keeps where it can. {found, path: [[x, y]], length, nearest_wall, why}."""
    if not 0 <= float(radius) <= 20:
        raise ValueError('radius is the robot\'s radius, from 0 to 20 m')
    distance = clearance(map_)
    blocked = distance <= float(radius)
    a, b = _place(map_, start, blocked, 'start'), _place(map_, goal, blocked, 'goal')
    for cell, what in ((a, 'start'), (b, 'goal')):
        if blocked[cell]:
            near = float(distance[cell])
            return {'found': False, 'why': f'The {what} is {"inside something" if near == 0 else f"{near * 1000:.0f} mm from a wall"}: a robot of radius {radius * 1000:.0f} mm does not fit there.'}
    rows, columns = blocked.shape
    penalty = np.where(distance < radius + keep_off, 1.0 + 3.0 * (1.0 - (distance - radius) / max(keep_off, 1e-9)), 1.0) if keep_off > 0 else np.ones(blocked.shape)
    best = np.full(blocked.shape, np.inf)
    came = np.full(blocked.shape + (2,), -1, np.int32)
    best[a] = 0.0
    queue = [(math.hypot(a[0] - b[0], a[1] - b[1]), 0.0, a)]
    moves = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0), (-1, -1, 1.41421356), (-1, 1, 1.41421356), (1, -1, 1.41421356), (1, 1, 1.41421356)]
    looked = 0
    while queue:
        _, cost, at = heapq.heappop(queue)
        if at == b:
            break
        if cost > best[at]:
            continue
        looked += 1
        if looked % 20000 == 0:
            _stopped(stop)
        for dr, dc, length in moves:
            r, c = at[0] + dr, at[1] + dc
            if not (0 <= r < rows and 0 <= c < columns) or blocked[r, c]:
                continue
            if dr and dc and (blocked[at[0] + dr, at[1]] or blocked[at[0], at[1] + dc]):      # no cutting a corner
                continue
            new = cost + length * penalty[r, c]
            if new < best[r, c]:
                best[r, c] = new
                came[r, c] = at
                heapq.heappush(queue, (new + math.hypot(r - b[0], c - b[1]), new, (r, c)))
    if not math.isfinite(best[b]):
        return {'found': False, 'why': f'No way through for a robot of radius {radius * 1000:.0f} mm: every gap between the start and the goal is narrower than {2 * radius * 1000:.0f} mm.',
                'looked': looked}
    cells = [b]
    while cells[-1] != a:
        cells.append(tuple(int(v) for v in came[cells[-1]]))
    cells.reverse()
    comfortable = distance > radius + keep_off * 0.5
    straight, at = [cells[0]], 0
    while at < len(cells) - 1:      # pull the path straight: the furthest cell seen in a free line, without giving up the margin where there was one
        ahead = len(cells) - 1
        while ahead > at + 1:
            free = _line_free(blocked, cells[at], cells[ahead])
            if free and (not comfortable[cells[at]] or not comfortable[cells[ahead]] or _line_free(~comfortable, cells[at], cells[ahead])):
                break
            ahead -= 1
        straight.append(cells[ahead])
        at = ahead
    path = [[float(start[0]), float(start[1])]] + [_point_of(map_, r, c) for r, c in straight[1:-1]] + [[float(goal[0]), float(goal[1])]]
    length = float(sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(path, path[1:])))
    nearest = min(float(distance[cell]) for cell in cells)
    return {'found': True, 'path': [[round(v, 4) for v in p] for p in path], 'length': round(length, 4), 'nearest_wall': round(nearest, 4), 'radius': float(radius),
            'looked': looked, 'cells': len(cells)}


def tour(map_, start, stops: list, radius: float = 0.25, keep_off: float = 0.3, back: bool = False, stop=None) -> dict:
    """The order to visit `stops` ([{name, at: [x, y]}]) in from `start`, and the route of every leg. `back` ends at the start again."""
    if not isinstance(stops, list) or not stops:
        raise ValueError('stops is a list of {"name", "at": [x, y]}')
    if len(stops) > 30:
        raise ValueError('A tour has at most 30 stops')
    points = [list(start)] + [list(row['at']) for row in stops]
    names = ['start'] + [str(row.get('name') or f'stop {n + 1}') for n, row in enumerate(stops)]
    legs = {}

    def leg(i, j):
        key = (min(i, j), max(i, j))
        if key not in legs:
            legs[key] = route(map_, points[key[0]], points[key[1]], radius, keep_off, stop)
        found = legs[key]
        return found['length'] if found['found'] else math.inf

    order, left = [0], set(range(1, len(points)))
    while left:
        nearest = min(left, key=lambda j: leg(order[-1], j))
        if not math.isfinite(leg(order[-1], nearest)):
            missing = [names[j] for j in sorted(left)]
            return {'found': False, 'why': f'No way to {", ".join(missing)} for a robot of radius {radius * 1000:.0f} mm.', 'order': [names[i] for i in order]}
        order.append(nearest)
        left.remove(nearest)

    def total(sequence):
        ends = sequence + ([0] if back else [])
        return sum(leg(a, b) for a, b in zip(ends, ends[1:]))

    improved = True
    while improved:      # swap two legs wherever that shortens the tour (2-opt)
        improved = False
        for i in range(1, len(order) - 1):
            for j in range(i + 1, len(order)):
                trial = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                if total(trial) + 1e-9 < total(order):
                    order, improved = trial, True
    ends = order + ([0] if back else [])
    path, lengths = [], []
    for a, b in zip(ends, ends[1:]):
        found = legs[(min(a, b), max(a, b))]
        points_ = found['path'] if a < b else found['path'][::-1]
        path += points_ if not path else points_[1:]
        lengths.append({'from': names[a], 'to': names[b], 'length': found['length']})
    return {'found': True, 'order': [names[i] for i in order[1:]], 'legs': lengths, 'path': path, 'length': round(sum(row['length'] for row in lengths), 4), 'back': bool(back)}


def drive(path: list, speed: float = 0.8, turn_rate: float = 90.0, acceleration: float = 0.6, look_ahead: float = 0.4, heading: float | None = None,
          fps: int = 20, map_=None, radius: float = 0.0) -> dict:
    """A two-wheel robot following `path` ([[x, y]]) by pure pursuit. speed m/s, turn_rate deg/s, acceleration m/s2, look_ahead m.
    {duration, frames: [[t, x, y, heading_deg, speed, turn_rate_deg]], strayed (largest distance from the path), arrived, hit}."""
    points = np.asarray(path, float).reshape(-1, 2)
    if len(points) < 2:
        raise ValueError('A drive needs a route of at least two points')
    for value, what, low, high in ((speed, 'speed (m/s)', 0.01, 20), (turn_rate, 'turn_rate (deg/s)', 1, 720), (acceleration, 'acceleration (m/s2)', 0.01, 20), (look_ahead, 'look_ahead (m)', 0.02, 20)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'{what} is a number from {low:g} to {high:g}')
    segments = np.diff(points, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    keep = lengths > 1e-9
    points = np.vstack([points[:1], points[1:][keep]])
    segments, lengths = np.diff(points, axis=0), lengths[keep]
    if not len(lengths):
        raise ValueError('The route\'s points are all the same place')
    along = np.concatenate([[0.0], np.cumsum(lengths)])
    total = float(along[-1])
    x, y = points[0]
    theta = math.atan2(segments[0][1], segments[0][0]) if heading is None else math.radians(float(heading))
    v, t, s_near = 0.0, 0.0, 0.0
    dt = 1.0 / 100.0
    every = max(1, int(round(1.0 / (fps * dt))))
    omega_top = math.radians(float(turn_rate))
    frames, strayed, n, hit = [], 0.0, 0, None
    blocked = None
    if map_ is not None:
        blocked = clearance(map_) <= float(radius)
    limit = total / max(speed, 1e-9) * 6 + 30

    def at(s):
        s = min(max(s, 0.0), total)
        k = min(int(np.searchsorted(along, s, side='right')) - 1, len(lengths) - 1)
        return points[k] + segments[k] * ((s - along[k]) / lengths[k])

    while t < limit:
        here = np.array([x, y])
        # the nearest point of the path, looked for a little ahead of the last one so the robot never turns back on a crossing path
        window = np.linspace(s_near, min(s_near + max(look_ahead, v * 0.5 + 0.2), total), 40)
        candidates = np.asarray([at(s) for s in window])
        gaps = np.linalg.norm(candidates - here, axis=1)
        s_near = float(window[int(np.argmin(gaps))])
        strayed = max(strayed, float(gaps.min()))
        left = total - s_near
        if left < 0.01 and v < 0.05:
            break
        aim = at(s_near + look_ahead)
        bearing = math.atan2(aim[1] - y, aim[0] - x)
        off = (bearing - theta + math.pi) % (2 * math.pi) - math.pi
        reach = max(float(np.linalg.norm(aim - here)), 1e-6)
        curvature = 2.0 * math.sin(off) / reach
        wanted = min(float(speed), math.sqrt(2.0 * acceleration * max(left, 0.0)) + 0.02)      # slow down in time to stop at the end
        if abs(off) > math.radians(60):      # facing well away: turn on the spot first
            wanted = 0.0
        if abs(curvature) * wanted > omega_top:
            wanted = omega_top / abs(curvature)
        v += max(-acceleration * dt, min(acceleration * dt, wanted - v))
        omega = max(-omega_top, min(omega_top, curvature * v if v > 0.02 else math.copysign(min(omega_top, abs(off) * 4.0), off)))
        if n % every == 0:
            frames.append([round(t, 3), round(float(x), 4), round(float(y), 4), round(math.degrees(theta), 2), round(v, 4), round(math.degrees(omega), 2)])
        x, y, theta = x + v * math.cos(theta) * dt, y + v * math.sin(theta) * dt, theta + omega * dt
        t += dt
        n += 1
        if blocked is not None and hit is None:
            row, column = _cell_of(map_, (x, y))
            if not (0 <= row < blocked.shape[0] and 0 <= column < blocked.shape[1]) or blocked[row, column]:
                hit = {'t': round(t, 3), 'at': [round(float(x), 4), round(float(y), 4)]}
    frames.append([round(t, 3), round(float(x), 4), round(float(y), 4), round(math.degrees(theta), 2), 0.0, 0.0])
    arrived = float(np.linalg.norm(np.array([x, y]) - points[-1])) < max(0.05, look_ahead * 0.25)
    out = {'duration': round(t, 3), 'frames': frames, 'strayed': round(strayed, 4), 'arrived': bool(arrived), 'length': round(total, 4), 'hit': hit,
           'mean_speed': round(total / t, 4) if t > 0 else 0.0}
    if not arrived:
        out['why'] = 'The robot did not get to the end of the route in time: lower the speed or the look-ahead distance.'
    elif hit:
        out['why'] = f"Following the route this way the robot runs into something after {hit['t']} s: a shorter look-ahead distance cuts corners less."
    return out


def nav2_files(map_, name: str = 'map', path: list | None = None) -> dict:
    """The map as Nav2's map server reads it: {'<name>.pgm': bytes, '<name>.yaml': text} and, with a path, '<name>_path.yaml'."""
    grid = np.asarray(map_['grid'])
    picture = np.where(grid[::-1] == TAKEN, 0, 254).astype(np.uint8)      # the picture's first row is the top of the map; black is taken
    pgm = f'P5\n# written by LOOM\n{grid.shape[1]} {grid.shape[0]}\n255\n'.encode('ascii') + picture.tobytes()
    yaml = (f'image: {name}.pgm\nmode: trinary\nresolution: {map_["cell"]:g}\norigin: [{map_["origin"][0]:.6f}, {map_["origin"][1]:.6f}, 0.0]\n'
            'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n')
    files = {f'{name}.pgm': pgm, f'{name}.yaml': yaml}
    if path:
        rows = ['# A route in the map frame, as nav_msgs/Path poses. Written by LOOM.', 'header:', '  frame_id: map', 'poses:']
        points = np.asarray(path, float).reshape(-1, 2)
        for n, point in enumerate(points):
            ahead = points[min(n + 1, len(points) - 1)] - points[max(n - 1, 0)]
            yaw = math.atan2(ahead[1], ahead[0])
            rows += ['  - header: {frame_id: map}', '    pose:', f'      position: {{x: {point[0]:.4f}, y: {point[1]:.4f}, z: 0.0}}',
                     f'      orientation: {{x: 0.0, y: 0.0, z: {math.sin(yaw / 2):.6f}, w: {math.cos(yaw / 2):.6f}}}']
        files[f'{name}_path.yaml'] = '\n'.join(rows) + '\n'
    return files


def summary(map_) -> dict:
    """A map without its cells, and the cells packed small for the 3D view: one text row per map row, '1' taken and '0' free."""
    grid = np.asarray(map_['grid'])
    return {**{key: value for key, value in map_.items() if key != 'grid'}, 'cells': [''.join('1' if v else '0' for v in row) for row in grid]}
