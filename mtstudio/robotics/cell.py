"""Laying out a robot cell: where to stand the robot so it reaches its work, and how far a person must be kept away.

- `place_base`: tries the robot at a grid of places (and turns about the vertical) and counts the targets it reaches from each, without
  running into itself or the scene. The model itself is not moved: each place is tried by moving the targets and the scene the other way,
  so the answer is "move the robot by this much" (or, the same thing, move the work the other way);
- `separation`: the least distance between a guard that senses a person and the nearest point the robot can reach, by the rule of
  ISO 13855: S = K x T + C. T is the time from sensing to standstill (the guard's response time plus the robot's stopping time), K the
  speed a person approaches at, C how far a hand gets past the sensing field before it is seen. With the robot's reach it gives the radius to
  keep clear. This is a first figure for laying a cell out. It is not a risk assessment and proves nothing about a real cell: stopping times
  come from the robot maker's data, and the cell is assessed to ISO 10218-2 by the person responsible for it.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics import kinematics
from mtstudio.robotics.model import Robot, checked_scene, matrix_rpy, rpy_matrix
from mtstudio.robotics.reach import check_target, orientation_of

GUARDS = {
    'light curtain': 'A light curtain or grid a person reaches through (the field stands upright)',
    'scanner': 'A laser scanner or mat a person walks onto (the field lies flat above the floor)',
    'two-hand': 'A two-hand control station',
}


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


def _moved_target(target: dict, shift, turn) -> dict:
    """A target as the robot sees it after the robot was moved by `shift` and turned by `turn` (a matrix): the inverse move of the target."""
    out = dict(target)
    out['position'] = [float(v) for v in turn.T @ (np.asarray(target['position'], float) - shift)]
    if target.get('rpy') is not None:
        out['rpy'] = matrix_rpy(turn.T @ rpy_matrix(target['rpy']))
    elif target.get('approach') is not None:
        out['approach'] = [float(v) for v in turn.T @ np.asarray(target['approach'], float)]
    return out


def _moved_scene(scene: dict, shift, turn) -> dict:
    scene = checked_scene(scene)
    out = {'floor': scene['floor'], 'objects': [], 'attached': scene['attached']}
    for item in scene['objects']:
        moved = dict(item)
        moved['at'] = [float(v) for v in turn.T @ (np.asarray(item['at'], float) - shift)]
        moved['rpy'] = matrix_rpy(turn.T @ rpy_matrix(item['rpy']))
        out['objects'].append(moved)
    return out


def place_base(robot: Robot, station: dict, targets: list | None = None, arm: str | None = None, span: float = 0.6, cells: int = 7, turns=(0,),
               with_scene: bool = True, stop=None, progress=None) -> dict:
    """Try the robot at `cells` x `cells` places within `span` metres each way of where it stands, at each of `turns` (degrees about the vertical).
    `targets` (default: the station's) are tool targets. Returns every place tried with how many targets it reaches, and the best one."""
    chosen = robot.arm(arm)
    wanted = [check_target(row, n) for n, row in enumerate(targets if targets is not None else station.get('targets') or [])]
    wanted = [row for row in wanted if 'position' in row]
    if not wanted:
        raise ValueError('Base placement needs tool targets (points the tool must reach): add targets first')
    if not 0.05 <= float(span) <= 10:
        raise ValueError('span is how far to try each way, from 0.05 to 10 m')
    cells = int(cells)
    if not 1 <= cells <= 21:
        raise ValueError('cells is how many places to try each way, from 1 to 21')
    turns = [float(t) for t in (turns or (0,))]
    if len(turns) > 12:
        raise ValueError('At most 12 turns')
    tcp = ((station.get('arms') or {}).get(chosen['name']) or {}).get('tcp')
    offsets = np.linspace(-span, span, cells) if cells > 1 else np.zeros(1)
    scene = checked_scene(station.get('scene'))
    has_scene = with_scene and (scene['objects'] or scene['floor'] is not None)
    rows, total, done = [], len(offsets) ** 2 * len(turns), 0
    for yaw in turns:
        turn = rpy_matrix([0, 0, yaw])
        for dx in offsets:
            for dy in offsets:
                _stopped(stop)
                shift = np.array([dx, dy, 0.0])
                here = robot.with_scene(_moved_scene(scene, shift, turn)) if has_scene else robot
                reached, worst, start, missed = 0, 1.0, None, []
                for target in wanted:
                    moved = _moved_target(target, shift, turn)
                    _, touch = kinematics.touch_at(here, chosen['name'], moved['position'])
                    found = kinematics.solve(here, moved['position'], arm=chosen['name'], orientation=orientation_of(moved), start=start, tcp=tcp, avoid_collisions=True, restarts=6,
                                             touch=touch)
                    if found['reached']:
                        reached += 1
                        worst = min(worst, float(found['dexterity'].get('condition', 0.0)))
                        start = found['values']
                    else:
                        missed.append(target['name'])
                rows.append({'dx': round(float(dx), 4), 'dy': round(float(dy), 4), 'turn': yaw, 'reached': reached, 'condition': round(worst if reached else 0.0, 4), 'missed': missed})
                done += 1
                if progress and done % 5 == 0:
                    progress(f'{done} of {total} places')
    best = max(rows, key=lambda row: (row['reached'], row['condition'], -abs(row['dx']) - abs(row['dy'])))
    here = next(row for row in rows if abs(row['dx']) < 1e-9 and abs(row['dy']) < 1e-9 and row['turn'] == turns[0]) if cells % 2 == 1 else None
    all_reached = [row for row in rows if row['reached'] == len(wanted)]
    return {'arm': chosen['name'], 'targets': len(wanted), 'places': rows, 'best': best, 'here': here, 'all_reached_places': len(all_reached), 'tried': len(rows),
            'span': float(span), 'step': round(float(offsets[1] - offsets[0]), 4) if cells > 1 else 0.0,
            'note': 'Each place is "the robot moved by dx, dy and turned": the model is not changed. Move the robot (or the work the other way) to use one.'}


def separation(guard: str = 'light curtain', stopping_time: float = 0.5, response_time: float = 0.03, resolution_mm: float = 14.0, field_height_mm: float = 300.0,
               robot: Robot | None = None, arm: str | None = None, tcp: dict | None = None, tool_length: float = 0.0) -> dict:
    """The least distance S between a guard and the hazard (ISO 13855, S = K x T + C), in mm, and the radius to keep clear when a robot is given.
    guard: 'light curtain' (resolution_mm is the smallest thing it sees, up to 70), 'scanner' (field_height_mm above the floor) or 'two-hand'."""
    if guard not in GUARDS:
        raise ValueError('guard is one of ' + ', '.join(GUARDS))
    for value, what, low, high in ((stopping_time, 'stopping_time (s, from the robot maker\'s stopping data)', 0.0, 30.0), (response_time, 'response_time (s, the guard and the safety controller)', 0.0, 5.0)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'{what} is a number from {low:g} to {high:g}')
    total = float(stopping_time) + float(response_time)
    steps = []
    if guard == 'light curtain':
        d = float(resolution_mm)
        if not 0 < d <= 70:
            raise ValueError('resolution_mm is the smallest object the curtain senses, above 0 and at most 70 mm (a coarser field does not guard a hand or arm)')
        if d <= 40:
            c = max(8.0 * (d - 14.0), 0.0)
            s, k = 2000.0 * total + c, 2000.0
            steps.append(f'S = 2000 mm/s x {total:.3f} s + 8 x ({d:g} - 14, not less than 0) = {s:.0f} mm')
            if s > 500:
                s, k = max(1600.0 * total + c, 500.0), 1600.0
                steps.append(f'above 500 mm, so with K = 1600 mm/s: S = {s:.0f} mm (not less than 500)')
            if s < 100:
                s = 100.0
                steps.append('not less than 100 mm')
        else:
            c, k = 850.0, 1600.0
            s = 1600.0 * total + c
            steps.append(f'resolution over 40 mm: S = 1600 mm/s x {total:.3f} s + 850 = {s:.0f} mm')
    elif guard == 'scanner':
        h = float(field_height_mm)
        if not 0 <= h <= 1000:
            raise ValueError('field_height_mm is the height of the sensing field above the floor, from 0 to 1000 mm')
        c, k = max(1200.0 - 0.4 * h, 850.0), 1600.0
        s = 1600.0 * total + c
        steps.append(f'S = 1600 mm/s x {total:.3f} s + (1200 - 0.4 x {h:g}, not less than 850) = {s:.0f} mm')
    else:
        c, k = 250.0, 1600.0
        s = max(1600.0 * total + c, 100.0)
        steps.append(f'S = 1600 mm/s x {total:.3f} s + 250 = {s:.0f} mm (C may be 0 when the buttons are shrouded)')
    out = {'guard': guard, 'guard_label': GUARDS[guard], 'S_mm': round(s, 1), 'K_mm_s': k, 'T_s': round(total, 4), 'C_mm': round(c, 1), 'steps': steps,
           'stopping_time': float(stopping_time), 'response_time': float(response_time),
           'note': 'A first figure for laying the cell out, by the rule of ISO 13855. Take the stopping time from the robot maker\'s stopping data at the '
                   'speed, reach and load you will run. It is not a risk assessment: the finished cell is assessed to ISO 10218-2.'}
    if robot is not None:
        chosen = robot.arm(arm)
        reach = kinematics.max_reach(robot, chosen, tcp) + max(float(tool_length), 0.0)
        centre = kinematics.arm_centre(robot, chosen)
        out.update(reach=round(reach, 4), centre=[round(float(v), 4) for v in centre], keep_clear_radius=round(reach + s / 1000.0, 4), arm=chosen['name'])
    return out
