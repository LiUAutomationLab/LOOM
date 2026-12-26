"""Robotics as evaluators: does the arm reach its targets, does its program run and how long is a cycle, what must its joints hold.

They build the robot from the parts of the model being measured (the one build every evaluator in a run shares) and its joints as Motion
reads them, so a draft is measured as it is written. The station (targets, scene, programs, limits) is the one saved beside the model.

  robot.reach     the saved targets solved one by one: how many the arm reaches, the reach radius, how near a singularity the worst one is.
  robot.program   a saved program played offline: does every step run, the cycle time, how far the tool travels.
  robot.holding   the largest torque gravity asks of any joint over many poses, beside the joints' limits.

Importing this module registers them.
"""
from __future__ import annotations

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, finding, measurement, register, symbol_at


def _robot(context):
    """(robot, station) of the model in this context."""
    def make():
        from mtstudio.harness import motion_evaluators
        from mtstudio.robotics import model as robots
        from mtstudio.robotics import station as stations
        if not robots.available():
            raise Unavailable(robots.NEEDS_MUJOCO)
        meshes = motion_evaluators._meshes(context)
        found = motion_evaluators.found(context)
        if not found['joints']:
            raise NotApplicable('The model has no joint driven by a parameter, so it is not a robot yet: bind a joint\'s angle or offset to a parameter.')
        robot = robots.from_parts(str(context.source_path), meshes, found)
        try:
            station = stations.check(stations.load(context.root, str(context.source_path)), robot)
        except ValueError as error:
            raise NotApplicable(f'The station saved beside this model no longer fits it: {error}') from None
        return robot, station
    return context.memo('robot.model', make)


def _arm(robot, name):
    try:
        return robot.arm(name or None)
    except ValueError as error:
        raise NotApplicable(str(error)) from None


def _reach(context, arm):
    from mtstudio.robotics import kinematics, reach, station as stations
    robot, station = _robot(context)
    chosen = _arm(robot, arm)
    tcp = stations.tcp_of(station, chosen['name'])
    radius = kinematics.max_reach(robot, chosen, tcp)
    rows = [measurement('reach', round(radius, 4), 'm', note='The furthest the tool point gets from the arm\'s first joint.'),
            measurement('joints', len(chosen['joints']), 'count', note=f"The joints of {chosen['name']}, base to tip: {', '.join(chosen['joints'])}.")]
    wanted = [row for row in station['targets'] if 'position' in row]
    if not wanted:
        rows.append(measurement('targets_reached', 0, 'count', note='No targets are saved for this model yet (Robotics > Manipulate > Targets).'))
        return rows
    solved = reach.targets(robot.with_scene(station['scene']), wanted, arm=chosen['name'], tcp=tcp)
    missed = [finding(row['name'], row.get('why', 'not reached')) for row in solved['targets'] if not row['reached']]
    worst = min((row['dexterity'].get('condition', 0.0) for row in solved['targets'] if row['reached'] and row.get('dexterity')), default=0.0)
    rows += [measurement('targets_reached', solved['reached'], 'count', note=f"Of {solved['of']} saved targets.", findings=missed),
             measurement('targets_missed', solved['of'] - solved['reached'], 'count', findings=missed),
             measurement('reach_share', round(solved['reached'] / solved['of'], 4), 'ratio'),
             measurement('worst_condition', round(float(worst), 4), 'ratio', note='How freely the tool moves at the worst reached target: under 0.02 is near a singularity.')]
    return rows


def _program(context, program):
    from mtstudio.robotics import program as programs
    robot, station = _robot(context)
    if not station['programs']:
        raise NotApplicable('No program is saved for this model yet (Robotics > Program).')
    name = program or station['programs'][0]['name']
    try:
        run = programs.run(robot, station, name)
    except ValueError as error:
        raise NotApplicable(str(error)) from None
    stopped = [finding(step['label'], step.get('why', ''), symbol_at(run['arm'])) for step in run['steps'] if not step['ok']]
    warned = [finding(step['label'], ' '.join(step['warnings'])) for step in run['steps'] if step.get('warnings')]
    return [measurement('runs', bool(run['ok']), '', note=run.get('why') or f"All {run['of']} steps run offline: reach, joint stops and collisions checked.", findings=stopped),
            measurement('cycle_time', run['duration'], 's', note='Timed inside the joints\' speed and acceleration limits: a controller\'s own planner differs in blends.'),
            measurement('steps_done', run['done'], 'count', note=f"Of {run['of']}."),
            measurement('tool_travel', run['tool_travel'], 'm'),
            measurement('warnings', len(warned), 'count', findings=warned)]


def _holding(context, payload, poses):
    from mtstudio.robotics import control
    robot, station = _robot(context)
    try:
        out = control.worst_holding(robot, station, None if payload is None or payload < 0 else payload, poses=int(poses))
    except ValueError as error:
        raise NotApplicable(str(error)) from None
    top = max(out['joints'], key=lambda row: row['load'])
    over = [finding(row['joint'], f"{row['load']:.1f} {row['unit']} to hold, limit {row['limit']:g}", symbol_at(row['joint'])) for row in out['joints'] if row.get('share', 0) > 1.0]
    shares = [row['share'] for row in out['joints'] if row.get('share') is not None]
    rows = [measurement('worst_hold_load', top['load'], 'nm' if top['unit'] == 'N m' else 'n', note=f"On {top['joint']}, the largest of {out['poses']} random poses. {out['note']}"),
            measurement('worst_joint', top['joint'], ''),
            measurement('over_limit', len(over), 'count', note='Joints whose holding load passes the limit saved for them.' if shares else 'No torque limits are saved (Robotics > Robot > Limits).', findings=over)]
    if shares:
        rows.append(measurement('worst_share', round(max(shares), 4), 'ratio', note='The largest holding load over its joint\'s limit.'))
    return rows


def register_robotics():
    register(Evaluator('robot.reach', 'Arm reaches its targets', 'Solve every target saved for the model (inverse kinematics inside the joint stops, clear of the arm and the scene): how many '
                       'are reached and why the others are not, the reach radius, and how near a singularity the worst one is.',
                       (Output('targets_reached', 'count', 'number', 'Saved targets the arm reaches'), Output('targets_missed', 'count', 'number', 'Saved targets it does not'),
                        Output('reach_share', 'ratio', 'number', 'Reached over all'), Output('reach', 'm', 'number', 'Furthest the tool gets from the first joint'),
                        Output('joints', 'count', 'number', 'Joints of the arm'), Output('worst_condition', 'ratio', 'number', 'Dexterity at the worst reached target (under 0.02: near a singularity)')),
                       _reach, requires=('model', 'mujoco'), fidelity=2, cost={'seconds': 15.0, 'money': 0.0},
                       args={'arm': {'type': 'text', 'default': '', 'description': 'The arm, when the model has more than one (empty: the longest)'}}))
    register(Evaluator('robot.program', 'Robot program runs', 'Play a saved robot program offline: every move checked for reach, joint stops and collisions (the scene and what the arm '
                       'holds included) and timed inside the joint limits.',
                       (Output('runs', '', 'bool', 'Every step can be done'), Output('cycle_time', 's', 'number', 'Time of one cycle'), Output('steps_done', 'count', 'number', 'Steps done before it stopped'),
                        Output('tool_travel', 'm', 'number', 'Path length of the tool point'), Output('warnings', 'count', 'number', 'Steps with a warning (a singularity, a slowed line)')),
                       _program, requires=('model', 'mujoco'), fidelity=2, cost={'seconds': 20.0, 'money': 0.0},
                       args={'program': {'type': 'text', 'default': '', 'description': 'The program\'s name (empty: the first saved)'}}))
    register(Evaluator('robot.holding', 'Joint holding load', 'The largest torque (a slide: force) gravity asks of any joint over many poses inside the stops, with what the arm carries, '
                       'beside the limits saved for the joints.',
                       (Output('worst_hold_load', 'nm', 'number', 'Largest holding torque of any joint (N for a slide)'), Output('worst_joint', '', 'text', 'The joint that holds it'),
                        Output('over_limit', 'count', 'number', 'Joints past their saved limit'), Output('worst_share', 'ratio', 'number', 'Largest load over its limit')),
                       _holding, requires=('model', 'mujoco'), fidelity=2, cost={'seconds': 10.0, 'money': 0.0},
                       args={'payload': {'type': 'number', 'default': -1.0, 'description': 'What the arm carries, kg (below 0: the station\'s payload)'},
                             'poses': {'type': 'number', 'default': 300, 'description': 'Random poses tried'}}))


register_robotics()
