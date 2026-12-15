"""The fishnet of a draped ply (geometry_ply_drape.py): where the threads of a cloth cross on a curved face, and where a point of the face lies in the cloth.

`skin.foot(p, reach)` is all the net asks of the face: how far a point stands off it, and the normal there."""
from __future__ import annotations

import math
from collections import deque

import numpy as np

LEAST_SINE = 0.05       # threads closer than 3 degrees to each other: the cell is shut
ROUNDS = 25


def unit(v):
    size = math.sqrt(v @ v)
    return v / size if size > 1e-15 else v * 0.0


def cross(a, b):      # numpy's own is slow on single vectors
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


class Net:
    """The crossings of the cloth on the face, one cell apart, out from the start point.

    The net grows from crossing to crossing while it lies over the face or by its edge. One further out is only worked out when one that is needed leans on
    it: behind a hole, or in a corner that both threads of the start point have passed."""

    def __init__(self, skin, origin, fibre, cell, edge, most):
        """edge: points along the outlines of the face; most: where to stop, for a cloth that runs round and round a tube."""
        self.skin, self.cell, self.edge = skin, cell, np.array(edge)
        normal = skin.foot(origin, cell / 4)[1]
        self.start, across = (origin, normal), cross(normal, fibre)
        self.ways = {(1, 0): fibre, (-1, 0): -fibre, (0, 1): across, (0, -1): -across}
        self.made = {(0, 0): self.start}      # None where the cloth cannot go on
        waiting, seen = deque([(0, 0)]), {(0, 0)}
        while waiting and len(self.made) < most:
            i, j = waiting.popleft()
            here = self._node((i, j))
            if here is None or not self._by_the_face(here[0]):
                continue
            for key in ((i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                if key not in seen:
                    seen.add(key)
                    waiting.append(key)
        self.nodes = {key: node for key, node in self.made.items() if node is not None}

    def _by_the_face(self, p):
        return float(((self.edge - p) ** 2).sum(axis=1).min()) < (2.5 * self.cell) ** 2 or self.skin.over(p)

    def _node(self, key):
        """The crossing at key, after those it leans on."""
        stack = [key]
        while stack:
            i, j = stack[-1]
            if (i, j) in self.made:
                stack.pop()
                continue
            a, b = (i > 0) - (i < 0), (j > 0) - (j < 0)
            needed = [(i - a, j - b), (i, j - b), (i - a, j)] if a and b else [(i - a, j - b), (i - 2 * a, j - 2 * b)][:2 if abs(i + j) > 1 else 1]
            left = [one for one in needed if one not in self.made]
            if left:
                stack += left
                continue
            stack.pop()
            before = [self.made[one] for one in needed]
            if any(node is None for node in before):
                self.made[(i, j)] = None
            elif a and b:
                self.made[(i, j)] = self._crossing(before[0][0], before[1], before[2])
            else:
                self.made[(i, j)] = self._straight(before[0], before[0][0] - before[1][0]) if len(before) > 1 else self._straight(before[0], self.ways[(a, b)], True)
        return self.made[key]

    def _chord(self, p, normal, q, there):
        """The straight length from p to q when they lie one cell apart along the face: it bends as far as the chord leans on the two normals."""
        d = q - p
        size = math.sqrt(d @ d)
        turn = (math.asin(min(1.0, abs(d @ normal) / size)) + math.asin(min(1.0, abs(d @ there) / size))) / 2
        return self.cell * (math.sin(turn) / turn if turn > 1e-6 else 1.0)

    def _straight(self, before, way, first=False):
        """The next crossing of a thread from the start point, the shortest way over the face: it leaves a crossing as it came in, seen from above. The first
        step has no step before it, and on a face that twists its chord lies a little beside the way the thread starts in."""
        p, normal = before
        start, size, tip = unit(way - (way @ normal) * normal), self.cell, 0.0
        along, beside = start, cross(normal, start)
        for _ in range(ROUNDS):
            q = p + size * (math.cos(tip) * along + math.sin(tip) * normal)
            off, there = self.skin.foot(q, self.cell / 4)
            grow = size * float((math.cos(tip) * normal - math.sin(tip) * along) @ there)
            if abs(grow) < 1e-3 * size:
                return None
            if first:
                along = unit(start - ((there - normal) @ start) * ((there - normal) @ beside) / 6 * beside)
            want = self._chord(p, normal, q, there)
            if abs(off) + abs(want - size) < 1e-7 * self.cell:
                return q, there
            tip, size = tip - max(-0.5, min(0.5, off / grow)), want
        return None

    def _crossing(self, corner, a, b):
        """The crossing one cell from a and from b, on the face, away from the corner that both start from. None where the cloth cannot go on."""
        (pa, na), (pb, nb) = a, b
        line = pb - pa
        wide = math.sqrt(line @ line)
        if wide < 1e-3 * self.cell:
            return None
        line = line / wide
        ra = rb = self.cell
        tip, side = 0.0, None
        for _ in range(ROUNDS):
            along = (ra * ra - rb * rb + wide * wide) / (2 * wide)
            tall = ra * ra - along * along
            if tall <= (1e-3 * self.cell) ** 2:
                return None
            tall, middle = math.sqrt(tall), pa + along * line
            if side is None:
                side = middle - corner
                side = side - (side @ line) * line
                if math.sqrt(side @ side) < 1e-4 * self.cell:
                    return None
                side = unit(side)
                up = cross(line, side)
            q = middle + tall * (math.cos(tip) * side + math.sin(tip) * up)
            off, there = self.skin.foot(q, self.cell / 4)
            grow = tall * float((math.cos(tip) * up - math.sin(tip) * side) @ there)
            if abs(grow) < 1e-3 * tall:
                return None
            from_a, from_b = self._chord(pa, na, q, there), self._chord(pb, nb, q, there)
            if abs(off) + abs(from_a - ra) + abs(from_b - rb) < 1e-7 * self.cell:
                return q, there
            tip, ra, rb = tip - max(-0.5, min(0.5, off / grow)), from_a, from_b
        return None

    def cells(self):
        """{(i, j): (its four corners in order, the angle between the threads, the normal)} for every cell that is not folded or shut."""
        found = {}
        for i, j in list(self.nodes):
            corners = [self.nodes.get(key) for key in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            if any(corner is None for corner in corners):
                continue
            angles = []
            for k, (p, normal) in enumerate(corners):
                a, b = (unit(way - (way @ normal) * normal) for way in (corners[(k + turn) % 4][0] - p for turn in (1, 3)))
                angles.append(math.atan2(float(cross(a, b) @ normal), float(a @ b)))
            if min(angles) <= 0 or min(map(math.sin, angles)) < LEAST_SINE:
                continue
            between = (angles[0] + angles[2] + 2 * math.pi - angles[1] - angles[3]) / 4
            found[(i, j)] = (np.array([p for p, _ in corners]), between, unit(sum(normal for _, normal in corners)))
        return found


class Cloth:
    """Where a point of the face lies in the cells of the net."""

    def __init__(self, net, cells):
        self.keys, self.cell, self.skin = list(cells), net.cell, net.skin
        self.corners = np.array([cells[key][0] for key in self.keys])
        self.middles = self.corners.mean(axis=1)
        self.normals = np.array([cells[key][2] for key in self.keys])

    def places(self, p):
        """Every (x, y) of the cloth that lies at p, the surest first; more than one when the cloth lies there twice, or p is on the side of a cell."""
        normal = self.skin.foot(p, self.cell / 4)[1]
        near = np.flatnonzero((np.linalg.norm(self.middles - p, axis=1) < 1.05 * self.cell) & (self.normals @ normal > 0.3))
        a = unit(cross(normal, np.array([1.0, 0.0, 0.0] if abs(normal[0]) < 0.7 else [0.0, 1.0, 0.0])))
        axes = np.array([a, cross(normal, a)]).T
        found = []
        for k in near:
            q0, q1, q2, q3 = ((corner - p) @ axes for corner in self.corners[k])
            x = y = 0.5
            for _ in range(15):
                (vx, vy), along, up = (1 - x) * (1 - y) * q0 + x * (1 - y) * q1 + x * y * q2 + (1 - x) * y * q3, (1 - y) * (q1 - q0) + y * (q2 - q3), (1 - x) * (q3 - q0) + x * (q2 - q1)
                det = along[0] * up[1] - up[0] * along[1]
                if abs(det) < 1e-9 * self.cell ** 2:
                    x = math.inf
                    break
                dx, dy = (up[1] * vx - up[0] * vy) / det, (along[0] * vy - along[1] * vx) / det
                x, y = x - dx, y - dy
                if abs(x) + abs(y) > 8 or abs(dx) + abs(dy) < 1e-12:
                    break
            out = max(-x, -y, x - 1, y - 1)
            if out < 1e-4:
                found.append((out, np.array([(self.keys[k][0] + x) * self.cell, (self.keys[k][1] + y) * self.cell])))
        return [place for _, place in sorted(found, key=lambda row: row[0])]
