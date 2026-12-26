"""Robot code from a program that ran offline: URScript (Universal Robots), RAPID (ABB), KRL (KUKA), and plain tables.

Each writer takes the answer of `program.run` (the moves as they were solved and timed) and writes the text a controller reads. What they
share, so the same offline program means the same motion on each make:

- joint moves are written as joint values, and so are straight moves where the language can turn joint values into a tool pose itself
  (URScript's movel takes joint positions; RAPID has CalcRobT). The robot then goes exactly where the offline run went, whatever the
  controller's frame conventions are. KRL has no such call in every version, so its straight moves are written as tool poses in the base frame;
- joint values are the model's own angles. A robot whose axes count from other zero positions, or turn the other way, needs `offsets` and
  `signs` (one per axis, applied as sign * angle + offset); the header of every file says so;
- gripper steps become a call to a routine with an empty body to fill in: no output is switched by guesswork;
- nothing here has run on a controller. Each file says so in its first lines, and names the maker's simulator to try it in.

Syntax was taken from the makers' manuals (UR Script Directory 5.26; ABB RAPID reference 3HAC 16581-1) and, for KRL, from published
post-processors, as KUKA's manual was not open to read.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re

from mtstudio.robotics.model import Robot, matrix_quat, rpy_matrix

LANGUAGES = {'urscript': 'URScript (Universal Robots)', 'rapid': 'RAPID (ABB)', 'krl': 'KRL (KUKA)', 'csv': 'Table of joint values over time (CSV)', 'json': 'The program as data (JSON)'}
ZONES = (1, 5, 10, 15, 20, 30, 40, 50, 60, 80, 100, 150, 200)
NOT_RUN = 'Written offline by LOOM and not yet run on a controller. Try it in {simulator} first, then on the robot at reduced speed.'


def identifier(text: str, limit: int = 24, lead: str = 'mt') -> str:
    name = re.sub(r'[^A-Za-z0-9_]+', '_', str(text)).strip('_') or lead
    if not name[0].isalpha():
        name = f'{lead}_{name}'
    return name[:limit]


def _axes(robot: Robot, arm: dict, values: dict, signs, offsets) -> list[float]:
    out = []
    for n, name in enumerate(arm['joints']):
        value = float(values[name])
        sign = float(signs[n]) if signs else 1.0
        offset = float(offsets[n]) if offsets else 0.0
        out.append(sign * value + offset)
    return out


def _mapping(arm: dict, signs, offsets):
    count = len(arm['joints'])
    for row, what in ((signs, 'signs'), (offsets, 'offsets')):
        if row is None:
            continue
        if not isinstance(row, (list, tuple)) or len(row) != count or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in row):
            raise ValueError(f'{what} is one number per axis of the arm ({count} here)')
    if signs is not None and any(abs(v) != 1 for v in signs):
        raise ValueError('signs are 1 or -1 (an axis turning the same way as the model\'s joint, or the other way)')


def _tcp(station: dict, arm_name: str) -> dict:
    return ((station.get('arms') or {}).get(arm_name) or {}).get('tcp') or {'xyz': [0.0, 0.0, 0.0], 'rpy': [0.0, 0.0, 0.0]}


def _rotvec(rpy) -> list[float]:
    from mtstudio.robotics.kinematics import _rotvec as rotvec
    return [float(v) for v in rotvec(rpy_matrix(rpy))]


def _header(run: dict, robot: Robot, simulator: str, mapped: bool) -> list[str]:
    lines = [f"Program {run['program']} for {robot.source_path}, arm {run['arm']}.", NOT_RUN.format(simulator=simulator),
             f"Offline cycle time {run['duration']:.2f} s (joint limits of the station, not this controller's own planner).",
             'Joint values are the model\'s own angles' + (', changed by the signs and offsets given.' if mapped else
                                                           ': if this robot counts an axis from another zero or the other way, export again with offsets and signs.')]
    if not run.get('ok', True):
        lines.append(f"The offline run stopped early: {run.get('why', '')} Only the steps before that are written.")
    return lines


def _moves(run: dict):
    """The steps that ran, in order."""
    return [step for step in run['steps'] if step['ok']]


def _number_of(name: str):
    found = re.search(r'(\d+)\s*$', name)
    return int(found.group(1)) if found else None


def urscript(run: dict, robot: Robot, station: dict, signs=None, offsets=None) -> dict:
    arm = robot.arm(run['arm'])
    if len(arm['joints']) != 6:
        raise ValueError(f"URScript is for six-axis Universal Robots arms: this arm has {len(arm['joints'])} joints")
    _mapping(arm, signs, offsets)
    name = identifier(run['program'], 30)
    tcp = _tcp(station, arm['name'])
    limits = station.get('limits') or {}
    from mtstudio.robotics.trajectory import joint_limits
    speed, acceleration = joint_limits(robot, arm['joints'], limits)
    top_v, top_a = float(min(speed)), float(min(acceleration))
    out = [f'# {line}' for line in _header(run, robot, 'URSim', bool(signs or offsets))]
    out += [f'def {name}():', '  def gripper_open():', '    # Put your gripper\'s open command here.', '    sleep(0.5)', '  end',
            '  def gripper_close():', '    # Put your gripper\'s close command here.', '    sleep(0.5)', '  end',
            f"  set_tcp(p[{', '.join(f'{v:.6f}' for v in (*tcp['xyz'], *_rotvec(tcp['rpy'])))}])   # the tool point from the flange: check its x and y against your flange"]
    payload = ((station.get('arms') or {}).get(arm['name']) or {}).get('payload_kg')
    if payload:
        out.append(f'  set_payload({payload:.3f})')
    for step in _moves(run):
        out.append(f"  # {step['n']}: {step['label']}")
        if step['do'] == 'move':
            blend = step.get('blend', 0.0)
            points = step['joint_path']
            for k, pose in enumerate(points):
                q = ', '.join(f'{math.radians(v):.6f}' for v in _axes(robot, arm, {**step['values'], **pose}, signs, offsets))
                r = blend if k == len(points) - 1 else max(blend, 0.01)
                if step['kind'] == 'linear':
                    out.append(f"  movel([{q}], a=1.2, v={step.get('speed', 0.25):.4f}, r={r:.4f})   # joint values: the controller works out the pose and goes there in a straight line")
                else:
                    share = float(step.get('speed', 1.0))
                    out.append(f'  movej([{q}], a={top_a:.4f}, v={top_v * share:.4f}, r={r:.4f})')
        elif step['do'] == 'wait':
            out.append(f"  sleep({step['seconds']:.3f})")
        elif step['do'] == 'gripper':
            out.append(f"  gripper_{step['state']}()")
        elif step['do'] == 'output':
            index = _number_of(step['name'])
            out.append(f"  set_standard_digital_out({index}, {'True' if step['value'] else 'False'})" if index is not None and 0 <= index <= 7
                       else f"  # Set {step['name']} {'on' if step['value'] else 'off'}: name an output number 0 to 7 (DO0 ... DO7) to have this written")
        elif step['do'] in ('attach', 'detach'):
            out.append(f"  # the part {step['object']} is {'held from here' if step['do'] == 'attach' else 'let go here'} (offline bookkeeping, no command)")
    out += ['end', f'{name}()', '']
    return {'language': 'urscript', 'files': [{'name': f'{name}.script', 'text': '\n'.join(out)}]}


def _zone(blend) -> str:
    if not blend:
        return 'fine'
    millimetres = float(blend) * 1000.0
    return f'z{min(ZONES, key=lambda z: abs(z - millimetres))}'


def rapid(run: dict, robot: Robot, station: dict, signs=None, offsets=None) -> dict:
    arm = robot.arm(run['arm'])
    count = len(arm['joints'])
    if count not in (6, 7):
        raise ValueError(f'RAPID is written here for six-axis arms and for seven-axis arms of the YuMi kind: this arm has {count} joints')
    _mapping(arm, signs, offsets)
    name = identifier(run['program'], 28)
    tcp = _tcp(station, arm['name'])
    quat = matrix_quat(rpy_matrix(tcp['rpy']))
    payload = ((station.get('arms') or {}).get(arm['name']) or {}).get('payload_kg') or 0.001
    lines = [f'  ! {line}' for line in _header(run, robot, 'RobotStudio', bool(signs or offsets))]
    if count == 7:
        lines.append('  ! Seven axes: the third joint of the chain is written as external axis eax_a, as a YuMi arm has it.')
    lines.append(f"  PERS tooldata mtTool := [TRUE, [[{', '.join(f'{v * 1000:.3f}' for v in tcp['xyz'])}], [{', '.join(f'{v:.6f}' for v in quat)}]], "
                 f'[{payload:.3f}, [0, 0, 1], [1, 0, 0, 0], 0, 0, 0]];')
    targets, body = [], []

    def target(values) -> str:
        axes = _axes(robot, arm, values, signs, offsets)
        if count == 7:
            robax, eax = [axes[0], axes[1], axes[3], axes[4], axes[5], axes[6]], f'{axes[2]:.4f}'
        else:
            robax, eax = axes, '9E9'
        label = f'jt{len(targets) + 1}'
        targets.append(f"  CONST jointtarget {label} := [[{', '.join(f'{v:.4f}' for v in robax)}], [{eax}, 9E9, 9E9, 9E9, 9E9, 9E9]];")
        return label

    for step in _moves(run):
        body.append(f"    ! {step['n']}: {step['label']}")
        if step['do'] == 'move':
            points = step['joint_path']
            for k, pose in enumerate(points):
                label = target({**step['values'], **pose})
                zone = _zone(step.get('blend')) if k == len(points) - 1 else 'z10'
                if step['kind'] == 'linear':
                    millimetres = float(step.get('speed', 0.25)) * 1000.0
                    body.append(f'    MoveL CalcRobT({label}, mtTool), [{millimetres:.1f}, 500, 5000, 1000], {zone}, mtTool;')
                else:
                    seconds = max(float(step['seconds']) / len(points), 0.05)
                    body.append(f'    MoveAbsJ {label}, v1000 \\T:={seconds:.2f}, {zone}, mtTool;')
        elif step['do'] == 'wait':
            body.append(f"    WaitTime {step['seconds']:.3f};")
        elif step['do'] == 'gripper':
            body.append(f"    Gripper{step['state'].capitalize()};")
        elif step['do'] == 'output':
            body.append(f"    SetDO {identifier(step['name'], 32, 'do')}, {1 if step['value'] else 0};")
        elif step['do'] in ('attach', 'detach'):
            body.append(f"    ! the part {step['object']} is {'held from here' if step['do'] == 'attach' else 'let go here'} (offline bookkeeping, no instruction)")
    text = [f'MODULE MT_{name}'] + lines + targets + ['', '  PROC GripperOpen()', '    ! Put your gripper\'s open instruction here.', '    WaitTime 0.5;', '  ENDPROC', '',
            '  PROC GripperClose()', '    ! Put your gripper\'s close instruction here.', '    WaitTime 0.5;', '  ENDPROC', '', '  PROC main()'] + body + ['  ENDPROC', 'ENDMODULE', '']
    return {'language': 'rapid', 'files': [{'name': f'MT_{name}.mod', 'text': '\n'.join(text)}]}


def krl(run: dict, robot: Robot, station: dict, signs=None, offsets=None) -> dict:
    arm = robot.arm(run['arm'])
    if len(arm['joints']) != 6:
        raise ValueError(f"KRL is written here for six-axis arms: this arm has {len(arm['joints'])} joints")
    _mapping(arm, signs, offsets)
    name = identifier(run['program'], 20)
    tcp = _tcp(station, arm['name'])
    out = ['&ACCESS RVP', '&REL 1', f'DEF {name} ( )'] + [f'; {line}' for line in _header(run, robot, 'KUKA.Sim or OfficeLite', bool(signs or offsets))]
    out += ['; Straight moves are tool poses in the base frame: the base frame here is the model\'s own origin and axes.',
            '; KUKA counts A1 the other way round from most models, and A2 and A3 from other zero positions: check signs and offsets before running.',
            ';FOLD INI', '  BAS (#INITMOV,0 )', ';ENDFOLD (INI)',
            f"  $TOOL = {{X {tcp['xyz'][0] * 1000:.3f},Y {tcp['xyz'][1] * 1000:.3f},Z {tcp['xyz'][2] * 1000:.3f},A {tcp['rpy'][2]:.3f},B {tcp['rpy'][1]:.3f},C {tcp['rpy'][0]:.3f}}}",
            '  $BASE = $NULLFRAME']
    for step in _moves(run):
        out.append(f"  ; {step['n']}: {step['label']}")
        if step['do'] == 'move':
            points = step['joint_path']
            if step['kind'] == 'linear':
                tool = step['tool']
                roll, pitch, yaw = tool['rpy']
                out.append(f"  $VEL.CP = {float(step.get('speed', 0.25)):.5f}")
                out.append(f"  LIN {{X {tool['position'][0] * 1000:.3f},Y {tool['position'][1] * 1000:.3f},Z {tool['position'][2] * 1000:.3f},A {yaw:.3f},B {pitch:.3f},C {roll:.3f}}}"
                           + (' C_DIS' if step.get('blend') else ''))
            else:
                out.append(f"  BAS (#VEL_PTP,{max(1, min(100, round(float(step.get('speed', 1.0)) * 100)))} )")
                for k, pose in enumerate(points):
                    axes = _axes(robot, arm, {**step['values'], **pose}, signs, offsets)
                    rounded = ' C_PTP' if (step.get('blend') or k < len(points) - 1) else ''
                    out.append('  PTP {' + ','.join(f'A{n + 1} {v:.4f}' for n, v in enumerate(axes)) + '}' + rounded)
        elif step['do'] == 'wait':
            out.append(f"  WAIT SEC {step['seconds']:.3f}")
        elif step['do'] == 'gripper':
            out.append(f"  ; gripper {step['state']}: put your gripper's command here")
            out.append('  WAIT SEC 0.5')
        elif step['do'] == 'output':
            index = _number_of(step['name'])
            out.append(f"  $OUT[{index}] = {'TRUE' if step['value'] else 'FALSE'}" if index is not None and index >= 1
                       else f"  ; Set {step['name']} {'on' if step['value'] else 'off'}: name an output number (OUT1 ...) to have this written")
        elif step['do'] in ('attach', 'detach'):
            out.append(f"  ; the part {step['object']} is {'held from here' if step['do'] == 'attach' else 'let go here'} (offline bookkeeping, no command)")
    out += ['END', '']
    return {'language': 'krl', 'files': [{'name': f'{name}.src', 'text': '\n'.join(out)}]}


def table(run: dict, robot: Robot, station: dict, signs=None, offsets=None) -> dict:
    """Time and every joint value of the offline run, one row per sample: for a spreadsheet, a plot, or a controller that follows a stream."""
    names = list(run['frames'][0][1]) if run['frames'] else []
    text = io.StringIO()
    writer = csv.writer(text, lineterminator='\n')
    writer.writerow(['time_s', *names, 'tool_x_m', 'tool_y_m', 'tool_z_m'])
    for frame in run['frames']:
        writer.writerow([frame[0], *[frame[1][name] for name in names], *frame[3]])
    return {'language': 'csv', 'files': [{'name': f"{identifier(run['program'], 40)}.csv", 'text': text.getvalue()}]}


def data(run: dict, robot: Robot, station: dict, signs=None, offsets=None) -> dict:
    keep = {key: run[key] for key in ('program', 'arm', 'joints', 'duration', 'ok', 'events') if key in run}
    keep['steps'] = [{key: value for key, value in step.items() if key != 'scene'} for step in run['steps']]
    keep['model'] = robot.source_path
    return {'language': 'json', 'files': [{'name': f"{identifier(run['program'], 40)}.json", 'text': json.dumps(keep, indent=1)}]}


WRITERS = {'urscript': urscript, 'rapid': rapid, 'krl': krl, 'csv': table, 'json': data}


def export(run: dict, robot: Robot, station: dict, language: str, signs=None, offsets=None) -> dict:
    """The files of one language: {language, label, files: [{name, text}], notes}."""
    if language not in WRITERS:
        raise ValueError('language is one of ' + ', '.join(WRITERS))
    if not run.get('steps'):
        raise ValueError('The program has no steps to write')
    if not any(step['ok'] for step in run['steps']):
        raise ValueError('No step of the program could be done offline, so there is nothing to write: ' + run.get('why', ''))
    out = WRITERS[language](run, robot, station, signs, offsets)
    out['label'] = LANGUAGES[language]
    out['notes'] = [NOT_RUN.format(simulator={'urscript': 'URSim', 'rapid': 'RobotStudio', 'krl': 'KUKA.Sim or OfficeLite'}.get(language, 'a simulator'))] if language in ('urscript', 'rapid', 'krl') else []
    if not run.get('ok', True):
        out['notes'].append('The offline run stopped early: only the steps before that are written. ' + run.get('why', ''))
    return out
