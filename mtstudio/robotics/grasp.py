"""Where a two-finger gripper can take hold of a thing: pairs of opposite faces, found on the thing's own shape.

A parallel gripper holds a thing between two points whose faces look at each other. The search (the "antipodal" test of grasp planning):
points are spread over the surface, from each one a line is sent straight in along the face's own direction, and where it leaves the
thing on the far side is the second finger's point. The pair is a grasp when
- the far face looks back within the friction cone (the angle whose tangent is the friction between finger and thing), so neither finger slips;
- the two points are no wider apart than the gripper opens, and no closer than it closes;
- the fingers reach it: the thing is no deeper, measured back along the way the gripper comes in, than the fingers are long.
Each grasp gets the ways the gripper can come in (across the closing line), from above first. Its score is higher the squarer the faces are
to the closing line, the nearer it passes to the thing's centre of mass (so the thing does not swing in the fingers) and the more opening is left over.
With a robot given, a grasp counts only if the arm reaches it with the tool pointing that way.

The answer is a list of tool targets (position: the point between the fingers; the tool's z is the way in, its x the closing line), best first.
It is geometry only: no weight, no finger shape beyond length and opening, no check that the thing can be lifted out of where it lies.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics import kinematics, shapes
from mtstudio.robotics.model import Robot, checked_scene, frame_from_axis, matrix_rpy, rpy_matrix

SAMPLES = 400
APPROACHES = 8
KEEP = 12


def _box(size):
    x, y, z = (float(v) / 2 for v in size)
    v = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]])
    f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return v, f


def _cylinder(size, sides=40):
    r, h = float(size[0]) / 2, float(size[1]) / 2
    ring = np.array([[r * math.cos(a), r * math.sin(a)] for a in np.linspace(0, 2 * math.pi, sides, endpoint=False)])
    v = np.vstack([np.column_stack([ring, np.full(sides, -h)]), np.column_stack([ring, np.full(sides, h)]), [[0, 0, -h], [0, 0, h]]])
    f = []
    for i in range(sides):
        j = (i + 1) % sides
        f += [[i, j, sides + j], [i, sides + j, sides + i], [2 * sides, j, i], [2 * sides + 1, sides + i, sides + j]]
    return v, np.asarray(f)


def _sphere(size, rings=14, sides=24):
    r = float(size[0]) / 2
    v, f = [[0, 0, r]], []
    for i in range(1, rings):
        t = math.pi * i / rings
        for j in range(sides):
            p = 2 * math.pi * j / sides
            v.append([r * math.sin(t) * math.cos(p), r * math.sin(t) * math.sin(p), r * math.cos(t)])
    v.append([0, 0, -r])
    for j in range(sides):
        f.append([0, 1 + j, 1 + (j + 1) % sides])
    for i in range(rings - 2):
        for j in range(sides):
            a, b = 1 + i * sides + j, 1 + i * sides + (j + 1) % sides
            c, d = a + sides, b + sides
            f += [[a, c, b], [b, c, d]]
    last = len(v) - 1
    for j in range(sides):
        f.append([last, 1 + (rings - 2) * sides + (j + 1) % sides, 1 + (rings - 2) * sides + j])
    return np.asarray(v, float), np.asarray(f)


def scene_mesh(item: dict) -> tuple[np.ndarray, np.ndarray]:
    """(vertices, triangles) of a scene thing where it stands."""
    v, f = {'box': _box, 'cylinder': _cylinder, 'sphere': _sphere}[item['kind']](item['size'])
    return v @ rpy_matrix(item['rpy']).T + np.asarray(item['at'], float), f


def thing_mesh(robot: Robot | None, station: dict | None, thing: str) -> tuple[np.ndarray, np.ndarray, str]:
    """The shape of a thing by name: something in the station's scene, or a part of the model (by its name in the browser)."""
    scene = checked_scene((station or {}).get('scene'))
    for item in scene['objects'] + scene['attached']:
        if item['name'] == thing:
            v, f = scene_mesh(item)
            return v, f, 'scene'
    if robot is not None:
        for key, label in robot.labels.items():
            if thing in (key, label):
                mesh = robot.part_mesh(key)
                if mesh is not None and len(mesh[1]):
                    return mesh[0], mesh[1], 'part'
    known = [item['name'] for item in scene['objects']] + (sorted(set(robot.labels.values())) if robot is not None else [])
    raise ValueError(f'Nothing called {thing!r}. Things: ' + (', '.join(known[:40]) or 'none: add a thing under Scene'))


def _first_exit(origin, direction, a, e1, e2, skip):
    """Distance along a ray to the nearest triangle (Moller-Trumbore over all triangles at once), and which one; (None, -1) when it meets none."""
    p = np.cross(direction, e2)
    det = np.einsum('ij,ij->i', e1, p)
    ok = np.abs(det) > 1e-14
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    t = origin - a
    u = np.einsum('ij,ij->i', t, p) * inv
    q = np.cross(t, e1)
    v = (q @ direction) * inv
    w = np.einsum('ij,ij->i', e2, q) * inv
    hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (w > 1e-7)
    hit[skip] = False
    if not hit.any():
        return None, -1
    index = int(np.argmin(np.where(hit, w, np.inf)))
    return float(w[index]), index


def candidates(vertices, triangles, max_opening: float = 0.08, min_opening: float = 0.0, finger_length: float = 0.04, friction: float = 0.5,
               samples: int = SAMPLES, seed: int = 0, keep: int = KEEP, prefer=(0, 0, -1)) -> dict:
    """Grasps of one shape (vertices in metres, in the frame the answer is wanted in). See the module text for what makes one."""
    vertices, triangles = np.asarray(vertices, float).reshape(-1, 3), np.asarray(triangles, int).reshape(-1, 3)
    if len(triangles) < 4:
        raise ValueError('The thing has no solid shape to take hold of')
    if not 0.001 <= float(max_opening) <= 2:
        raise ValueError('max_opening is how wide the gripper opens, from 0.001 to 2 m')
    if not 0 <= float(min_opening) < float(max_opening):
        raise ValueError('min_opening is how far the gripper closes: 0 or more, and less than max_opening')
    if not 0.002 <= float(finger_length) <= 1:
        raise ValueError('finger_length is from 0.002 to 1 m')
    if not 0.05 <= float(friction) <= 2:
        raise ValueError('friction is the friction between finger and thing, from 0.05 to 2 (0.5 suits rubber pads on metal or plastic)')
    a = vertices[triangles[:, 0]]
    e1, e2 = vertices[triangles[:, 1]] - a, vertices[triangles[:, 2]] - a
    normals = np.cross(e1, e2)
    areas = np.linalg.norm(normals, axis=1) / 2
    good = areas > 1e-14
    normals = np.where(good[:, None], normals / np.maximum(2 * areas[:, None], 1e-30), 0)
    volume = shapes.solid_volume(vertices, triangles)
    if volume < 0:      # wound inside out
        normals = -normals
    centre_of_mass = _centre(vertices, triangles)
    rng = np.random.default_rng(seed)
    chosen = rng.choice(len(triangles), size=int(samples), p=areas / areas.sum())
    r1, r2 = np.sqrt(rng.random(len(chosen))), rng.random(len(chosen))
    points = a[chosen] + e1[chosen] * (r1 * (1 - r2))[:, None] + e2[chosen] * (r1 * r2)[:, None]
    cone = math.atan(float(friction))
    size = float(np.linalg.norm(vertices.max(axis=0) - vertices.min(axis=0)))
    prefer = np.asarray(prefer, float)
    prefer = prefer / max(np.linalg.norm(prefer), 1e-12)
    found, too_wide, slips, deep = [], 0, 0, 0
    for point, face in zip(points, chosen):
        inward = -normals[face]
        width, far = _first_exit(point, inward, a, e1, e2, face)
        if width is None:
            continue
        angle = math.acos(float(np.clip(normals[far] @ inward, -1.0, 1.0)))      # 0: the far face is square to the closing line
        if angle > cone:
            slips += 1
            continue
        if not float(min_opening) <= width <= float(max_opening):
            too_wide += 1
            continue
        middle = point + inward * width / 2
        side = frame_from_axis(inward)
        ways = []
        for k in range(APPROACHES):
            turn = 2 * math.pi * k / APPROACHES
            way = math.cos(turn) * side[0] + math.sin(turn) * side[1]      # across the closing line (the frame's rows are x, y, z)
            depth, _ = _first_exit(middle, -way, a, e1, e2, -1)      # how much of the thing lies between the grasp and the gripper's palm
            if depth is None or depth <= float(finger_length):
                ways.append((float(way @ prefer), way, 0.0 if depth is None else depth))
        if not ways:
            deep += 1
            continue
        ways.sort(key=lambda row: -row[0])
        offset = middle - centre_of_mass
        lever = float(np.linalg.norm(offset - inward * float(offset @ inward)))
        score = 0.45 * math.cos(angle) + 0.35 * max(0.0, 1.0 - lever / max(size / 2, 1e-9)) + 0.2 * (1.0 - width / float(max_opening))
        found.append({'score': score, 'middle': middle, 'axis': inward, 'width': width, 'angle': angle, 'lever': lever, 'ways': ways})
    found.sort(key=lambda row: -row['score'])
    kept = []
    for row in found:      # one of each: grasps a few millimetres apart along the same line are the same grasp
        if any(np.linalg.norm(row['middle'] - other['middle']) < max(0.004, size * 0.04) and abs(float(row['axis'] @ other['axis'])) > 0.985 for other in kept):
            continue
        kept.append(row)
        if len(kept) >= int(keep):
            break
    grasps = []
    for n, row in enumerate(kept):
        way = row['ways'][0][1]
        x = row['axis'] - way * float(row['axis'] @ way)
        x = x / np.linalg.norm(x)
        rotation = np.column_stack([x, np.cross(way, x), way])
        grasps.append({'name': f'grasp {n + 1}', 'position': [round(float(v), 5) for v in row['middle']], 'rpy': matrix_rpy(rotation),
                       'approach': [round(float(v), 5) for v in way], 'closing': [round(float(v), 5) for v in row['axis']], 'width': round(row['width'], 5),
                       'score': round(row['score'], 4), 'face_angle_deg': round(math.degrees(row['angle']), 2), 'off_centre': round(row['lever'], 5),
                       'ways': [[round(float(v), 5) for v in w[1]] for w in row['ways']]})
    why = None
    if not grasps:
        if too_wide and too_wide >= slips:
            why = f'Every pair of opposite faces is wider than the gripper opens ({max_opening * 1000:.0f} mm) or closer than it closes.'
        elif deep:
            why = f'The fingers ({finger_length * 1000:.0f} mm) are too short to reach any pair of opposite faces.'
        else:
            why = 'No two faces look at each other squarely enough to be held without slipping: try more friction, or another kind of gripper.'
    return {'grasps': grasps, 'tried': int(samples), 'found': len(found), 'centre_of_mass': [round(float(v), 5) for v in centre_of_mass], 'size': round(size, 5),
            **({'why': why} if why else {})}


def _centre(vertices, triangles) -> np.ndarray:
    a, b, c = vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]
    volumes = np.einsum('ij,ij->i', a, np.cross(b, c)) / 6.0
    total = volumes.sum()
    if abs(total) < 1e-15:
        return vertices.mean(axis=0)
    return ((a + b + c) / 4.0 * volumes[:, None]).sum(axis=0) / total


def plan(robot: Robot | None, station: dict | None, thing: str, arm: str | None = None, max_opening: float = 0.08, min_opening: float = 0.0,
         finger_length: float = 0.04, friction: float = 0.5, samples: int = SAMPLES, seed: int = 0, keep: int = KEEP, reachable_only: bool = True) -> dict:
    """Grasps of a named thing. With a robot that has an arm, each grasp is tried by the arm (the way in that it reaches, from above first) and
    says whether it is reached; `reachable_only` leaves out the ones it is not."""
    vertices, triangles, kind = thing_mesh(robot, station, thing)
    out = candidates(vertices, triangles, max_opening, min_opening, finger_length, friction, samples, seed, keep=max(int(keep) * 3, int(keep)))
    out.update(thing=thing, kind=kind)
    if robot is None or not robot.arms:
        out['grasps'] = out['grasps'][:int(keep)]
        return out
    chosen = robot.arm(arm)
    tcp = (((station or {}).get('arms') or {}).get(chosen['name']) or {}).get('tcp')
    scene = checked_scene((station or {}).get('scene'))
    # the thing itself is not an obstacle to the hand that takes it: the fingers close on it
    cell = robot.with_scene({'floor': scene['floor'], 'objects': [item for item in scene['objects'] if item['name'] != thing], 'attached': scene['attached']})
    rows, start = [], None
    for grasp in out['grasps']:
        reached = None
        x = np.asarray(grasp['closing'], float)
        for way in grasp['ways']:
            way = np.asarray(way, float)
            ax = x - way * float(x @ way)
            ax = ax / np.linalg.norm(ax)
            rotation = np.column_stack([ax, np.cross(way, ax), way])
            for flip in (rotation, rotation @ rpy_matrix([0, 0, 180])):      # the gripper may close either way round
                found = kinematics.solve(cell, grasp['position'], arm=chosen['name'], orientation={'rpy': matrix_rpy(flip)}, start=start, tcp=tcp, avoid_collisions=True, restarts=4)
                if found['reached']:
                    reached = (way, flip, found)
                    break
            if reached:
                break
        row = {key: value for key, value in grasp.items() if key != 'ways'}
        if reached:
            row.update(reached=True, approach=[round(float(v), 5) for v in reached[0]], rpy=matrix_rpy(reached[1]), values=reached[2]['values'])
            start = reached[2]['values']
        else:
            row.update(reached=False, why='The arm does not reach it from any way in without running into something')
        if reached or not reachable_only:
            rows.append(row)
        if len([r for r in rows if r.get('reached')]) >= int(keep):
            break
    for n, row in enumerate(rows):
        row['name'] = f'{thing}: grasp {n + 1}'
    if not rows and out['grasps']:
        out['why'] = f'{len(out["grasps"])} grasps hold the thing, but the arm reaches none of them: move the thing nearer or stand the robot elsewhere (Program > Base placement).'
    out.update(grasps=rows[:int(keep)], arm=chosen['name'])
    return out
