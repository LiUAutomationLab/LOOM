"""Whether an assembly can be put together, and in what order: it is taken apart, part by part, each along a straight way out, and the order turned round is how it goes
together (assembly by disassembly; Wilson's blocking graphs). The watch of 2027-01-02 needed a check written by hand for this: every part touched its neighbours and no
check said whether a hand could ever have put it there.

    plan(parts) -> {'steps': [{'parts', 'way'}] in the order they go in (way None: no straight way), 'stuck': {name: [what stands in its way]}, 'done': bool}

For two parts and a direction, both are looked at along it as two height maps: one cannot leave where the other stands above it. Strips a cell or two wide do not count
(a pin in a tight hole, a press fit, a mesh's own error), so a lip thinner than that is not seen: a snap fit reads as free. Only straight ways are tried, so what goes in
with a turn, a bend or in two moves is told as "no straight way", which is not "impossible"."""
from __future__ import annotations

import math
import re
import time

import numpy as np

CELLS = 56
STRIP = 1            # cells taken off all round what stands in the way, before it counts
SECONDS = 45.0
MOST = 70            # groups of bodies
AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}
SCREW = re.compile(r'\bM\s?(\d+(?:\.\d+)?)', re.I)


def _frame(way) -> np.ndarray:
    """Rows u, v, w with w along the way."""
    w = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross(w, (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (1.0, 0.0, 0.0))
    u /= np.linalg.norm(u)
    return np.array([u, np.cross(w, u), w])


def _triangles(meshes: list[dict]) -> np.ndarray:
    return np.concatenate([np.asarray(mesh['vertices'], float).reshape(-1, 3)[np.asarray(mesh['triangles'], int).reshape(-1, 3)] for mesh in meshes])


def _spread(corners: np.ndarray, count: int) -> np.ndarray:
    """Points over small triangles, `count` to a side."""
    i, j = np.meshgrid(np.arange(count + 1), np.arange(count + 1))
    keep = i + j <= count
    a, b = (i[keep] / count)[:, None], (j[keep] / count)[:, None]
    return (corners[:, None, 0] * (1 - a - b) + corners[:, None, 1] * a + corners[:, None, 2] * b).reshape(-1, 3)


def _heights(corners: np.ndarray, low, cell: float, shape) -> tuple[np.ndarray, np.ndarray]:
    """(lowest, highest) surface over each cell; inf and -inf where there is none."""
    bottom, top = np.full(shape, np.inf), np.full(shape, -np.inf)
    high = low + np.array(shape) * cell
    corners = corners[((corners[:, :, :2].max(1) >= low) & (corners[:, :, :2].min(1) <= high)).all(1)]
    if not len(corners):
        return bottom, top
    wide = (corners[:, :, :2].max(1) - corners[:, :, :2].min(1)).max(1) / cell
    for least, most, count in ((-1, 0.9, 1), (0.9, 3.6, 5), (3.6, 12, 17)):      # small ones by points
        some = corners[(wide > least) & (wide <= most)]
        if len(some):
            points = _spread(some, count)
            at = np.floor((points[:, :2] - low) / cell).astype(int)
            inside = ((at >= 0) & (at < shape)).all(1)
            at, w = at[inside], points[inside, 2]
            np.minimum.at(bottom, (at[:, 0], at[:, 1]), w)
            np.maximum.at(top, (at[:, 0], at[:, 1]), w)
    large = corners[wide > 12]      # large ones by their plane, at the middle of each cell
    one, two = large[:, 1] - large[:, 0], large[:, 2] - large[:, 0]
    area = one[:, 0] * two[:, 1] - one[:, 1] * two[:, 0]
    flat = np.abs(area) > 1e-3 * cell * cell      # one that stands on edge has its heights from its neighbours
    large, one, two, area = large[flat], one[flat], two[flat], area[flat]
    u, v = low[0] + (np.arange(shape[0]) + 0.5) * cell, low[1] + (np.arange(shape[1]) + 0.5) * cell
    for at in range(0, len(large), 256):
        corner, p, q, whole = large[at:at + 256, 0], one[at:at + 256], two[at:at + 256], area[at:at + 256, None, None]
        du, dv = (u[None, :] - corner[:, :1])[:, :, None], (v[None, :] - corner[:, 1:2])[:, None, :]
        a = (du * q[:, 1, None, None] - dv * q[:, 0, None, None]) / whole
        b = (dv * p[:, 0, None, None] - du * p[:, 1, None, None]) / whole
        inside = (a >= -1e-9) & (b >= -1e-9) & (a + b <= 1 + 1e-9)
        w = corner[:, 2, None, None] + a * p[:, 2, None, None] + b * q[:, 2, None, None]
        bottom, top = np.minimum(bottom, np.where(inside, w, np.inf).min(0)), np.maximum(top, np.where(inside, w, -np.inf).max(0))
    return bottom, top


def _solid(mask: np.ndarray, strip: int) -> bool:
    """Whether anything is left of a patch with `strip` cells taken off all round."""
    for _ in range(strip):
        if not mask.any():
            return False
        grown = np.pad(mask, 1)
        mask = np.logical_and.reduce([grown[1 + i:grown.shape[0] - 1 + i, 1 + j:grown.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    return bool(mask.any())


def _in_the_way(a: np.ndarray, b: np.ndarray, thread_mm: float) -> tuple[bool, bool]:
    """(b stops a from leaving along +w, along -w). Both as triangles in the frame of the way."""
    box = lambda rows: (rows.reshape(-1, 3).min(0), rows.reshape(-1, 3).max(0))
    (low_a, high_a), (low_b, high_b) = box(a), box(b)
    low, high = np.maximum(low_a, low_b)[:2], np.minimum(high_a, high_b)[:2]
    size = high - low
    if (size <= 1e-6).any():
        return False, False
    slack = 0.02 * min(high_a[2] - low_a[2], high_b[2] - low_b[2]) + 5e-6
    up, down = high_b[2] > low_a[2] + slack, low_b[2] < high_a[2] - slack
    if not up and not down:
        return False, False
    cell = max(size.max() / CELLS, 1e-6)
    low = low - 2 * cell
    shape = tuple(np.ceil(size / cell).astype(int) + 4)
    (bottom_a, top_a), (bottom_b, top_b) = _heights(a, low, cell, shape), _heights(b, low, cell, shape)
    both = np.isfinite(bottom_a) & np.isfinite(bottom_b)
    strip = max(STRIP, math.ceil(0.12e-3 * thread_mm / cell)) if thread_mm else STRIP      # a thread in its hole is a ring of an eighth of its size: it screws out
    return bool(up and _solid(both & (top_b > bottom_a + slack), strip)), bool(down and _solid(both & (bottom_b < top_a - slack), strip))


def _closed(name, blocked: dict, left: set) -> set:
    """The part with everything that stands in its way, and in theirs: what leaves together."""
    group, queue = {name}, [name]
    while queue:
        for other in blocked.get(queue.pop(), ()):
            if other in left and other not in group:
                group.add(other)
                queue.append(other)
    return group


def _thread(meshes: list[dict]) -> float:
    for mesh in meshes:
        said = mesh.get('properties') or {}
        for words in (said.get('Thread'), said.get('Standard'), said.get('Description')):
            if found := SCREW.search(str(words or '')):
                return float(found[1])
    return 0.0


def plan(parts: dict, *, seconds: float = SECONDS, ways: list | None = None) -> dict:
    """`parts`: name -> its meshes ({'vertices', 'triangles', 'properties'}), in metres. `ways`: directions to try beside x, y and z."""
    started, names = time.monotonic(), list(parts)
    frames = {name: _frame(way) for name, way in AXES.items()}
    for way in ways or []:
        if all(abs(float(np.dot(frame[2], np.asarray(way) / np.linalg.norm(way)))) < 0.999 for frame in frames.values()):
            frames[f'({", ".join(f"{value:.2f}" for value in way)})'] = _frame(way)
    corners, threads = {name: _triangles(meshes) for name, meshes in parts.items()}, {name: _thread(meshes) for name, meshes in parts.items()}
    blocked = {sign + axis: {name: set() for name in names} for axis in frames for sign in '+-'}
    for axis, frame in frames.items():
        seen = {name: rows @ frame.T for name, rows in corners.items()}
        for at, a in enumerate(names):
            for b in names[at + 1:]:
                if time.monotonic() - started > seconds:
                    return {'steps': [], 'stuck': {}, 'done': False}
                up, down = _in_the_way(seen[a], seen[b], max(threads[a], threads[b]))
                if up:
                    blocked[f'+{axis}'][a].add(b), blocked[f'-{axis}'][b].add(a)
                if down:
                    blocked[f'-{axis}'][a].add(b), blocked[f'+{axis}'][b].add(a)
    size = {name: float(np.ptp(rows.reshape(-1, 3), axis=0).prod()) for name, rows in corners.items()}
    steps, stuck = _apart(set(names), blocked, size, None)
    for name in sorted(stuck, key=lambda name: -size[name]):      # one that comes out by itself once the others are gone is not held: the posts under a dial that a clamp holds
        fewer = {other: held for other, held in stuck.items() if other != name}
        again = _apart(set(names), blocked, size, fewer)
        if again:
            (steps, _), stuck = again, fewer
    return {'steps': steps[::-1], 'stuck': stuck, 'done': True}


def _apart(whole: set, blocked: dict, size: dict, free: dict | None) -> tuple[list[dict], dict] | None:
    """(steps, {part no straight way takes out: what holds it}) of taking the whole apart. `free`: the only parts that may go in a way of their own; None when they do not do."""
    steps, stuck, groups = [], {}, [whole]
    while groups:
        left = groups.pop()
        while len(left) > 1:
            best = None
            for way, graph in blocked.items():
                for name in sorted(left):
                    group = _closed(name, graph, left)
                    if len(group) < len(left) and (best is None or len(group) < len(best[0])):
                        best = group, way
                if best and len(best[0]) == 1:
                    break
            if best:
                group, way = best
                steps.append({'parts': sorted(group), 'way': ('-' if way[0] == '+' else '+') + way[1:]})      # it goes in against the way it comes out
                if len(group) > 1:
                    groups.append(set(group))      # put together by itself first
                left -= group
                continue
            holds = {name: min((graph[name] & left for graph in blocked.values()), key=len) for name in left if free is None or name in free}
            if not holds:
                return None
            name = min(holds, key=lambda name: (len(holds[name]), size[name], name))      # held by the fewest, then the smallest: it goes in by a turn, a bend or a spring of its own
            stuck[name] = sorted(holds[name])
            steps.append({'parts': [name], 'way': None})
            left -= {name}
        if left:
            steps.append({'parts': sorted(left), 'way': ''})
    return steps, stuck


def held_text(found: dict) -> str:
    """The parts no straight way reaches, in one sentence."""
    if not found['stuck']:
        return 'Every part goes in along a straight way.'
    rows = [f'{name} (past {", ".join(held[:3])})' for name, held in found['stuck'].items()]
    return (f'No straight way in for {"; ".join(rows[:8])}{f"; and {len(rows) - 8} more" if len(rows) > 8 else ""}. Right for a seal that stretches, a spring bar, a bayonet or a clip that bends. '
            'Otherwise open the part around it, split that in two, or make it from the other side.')


def order_text(found: dict) -> str:
    """The order parts go in: "Case; then Dial along -z; then Hands + Post along -z"."""
    rows = []
    for step in found['steps'][:40]:
        name = ' + '.join(step['parts'][:4]) + (f' and {len(step["parts"]) - 4} more' if len(step['parts']) > 4 else '')
        rows.append(name + (f' along {step["way"]}' if step['way'] else ' (its own way)' if step['way'] is None else ''))
    return '; then '.join(rows)
